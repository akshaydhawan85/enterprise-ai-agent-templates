"""
Credit Underwriting Agent — Bedrock Converse Orchestrator
Runs the agent loop with tool use, max 8 rounds, streaming support.
"""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator, Optional

import boto3
from botocore.exceptions import ClientError

from agent.system_prompt import SYSTEM_PROMPT
from agent.tools import TOOL_SPECS, execute_tool
from config import settings
from model_gateway import create_client

logger = logging.getLogger(__name__)

MAX_ROUNDS = 8


class CreditUnderwritingOrchestrator:
    """Orchestrates the credit underwriting agent loop using Amazon Bedrock Converse API."""

    def __init__(
        self,
        model_id: Optional[str] = None,
        max_rounds: int = MAX_ROUNDS,
        system_prompt: Optional[str] = None,
    ):
        self.model_id = model_id or settings.bedrock_model_id
        self.max_rounds = max_rounds
        self.system_prompt = system_prompt or SYSTEM_PROMPT

        # Initialize Bedrock client
        client_kwargs: dict[str, Any] = {"region_name": settings.aws_region}
        if settings.aws_access_key_id and settings.aws_secret_access_key:
            client_kwargs["aws_access_key_id"] = settings.aws_access_key_id
            client_kwargs["aws_secret_access_key"] = settings.aws_secret_access_key

        try:
            self.bedrock = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", **client_kwargs))
        except Exception as e:
            logger.warning(f"Could not initialize Bedrock client: {e}. Using mock mode.")
            self.bedrock = None

    def _build_messages(
        self, user_message: str, conversation_history: Optional[list[dict[str, Any]]] = None
    ) -> list[dict[str, Any]]:
        """Build the messages array for the Converse API."""
        messages = []

        if conversation_history:
            messages.extend(conversation_history)

        messages.append({
            "role": "user",
            "content": [{"text": user_message}],
        })

        return messages

    async def run(
        self,
        user_message: str,
        conversation_history: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """Run the agent loop. Returns the final response with tool use history."""

        messages = self._build_messages(user_message, conversation_history)
        tool_use_log: list[dict[str, Any]] = []
        rounds = 0

        while rounds < self.max_rounds:
            rounds += 1
            logger.info(f"Agent round {rounds}/{self.max_rounds}")

            # Call Bedrock Converse
            response = await self._call_converse(messages)

            if response is None:
                # Mock mode fallback
                return await self._mock_response(user_message, tool_use_log)

            stop_reason = response.get("stopReason", "end_turn")
            output_message = response.get("output", {}).get("message", {})

            # Add assistant message to conversation
            messages.append(output_message)

            # Check if the model wants to use tools
            if stop_reason == "tool_use":
                tool_results = []

                for content_block in output_message.get("content", []):
                    if "toolUse" in content_block:
                        tool_use = content_block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use["input"]
                        tool_use_id = tool_use["toolUseId"]

                        logger.info(f"Executing tool: {tool_name}")

                        try:
                            result = await execute_tool(tool_name, tool_input)
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": result}],
                                }
                            })
                            tool_use_log.append({
                                "round": rounds,
                                "tool": tool_name,
                                "input": tool_input,
                                "output": result,
                                "status": "success",
                            })
                        except Exception as e:
                            logger.error(f"Tool execution error: {tool_name}: {e}")
                            error_result = {"error": str(e)}
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": error_result}],
                                    "status": "error",
                                }
                            })
                            tool_use_log.append({
                                "round": rounds,
                                "tool": tool_name,
                                "input": tool_input,
                                "output": error_result,
                                "status": "error",
                            })

                # Add tool results as user message
                messages.append({
                    "role": "user",
                    "content": tool_results,
                })
            else:
                # Model is done — extract final text
                final_text = ""
                for content_block in output_message.get("content", []):
                    if "text" in content_block:
                        final_text += content_block["text"]

                return {
                    "response": final_text,
                    "rounds": rounds,
                    "tool_use_log": tool_use_log,
                    "messages": messages,
                    "usage": response.get("usage", {}),
                }

        # Max rounds reached
        logger.warning(f"Agent reached max rounds ({self.max_rounds})")
        return {
            "response": "Analysis incomplete — maximum processing rounds reached. Please review the partial results below.",
            "rounds": rounds,
            "tool_use_log": tool_use_log,
            "messages": messages,
            "max_rounds_reached": True,
        }

    async def _call_converse(
        self, messages: list[dict[str, Any]]
    ) -> Optional[dict[str, Any]]:
        """Call the Bedrock Converse API."""
        if self.bedrock is None:
            return None

        try:
            response = self.bedrock.converse(
                modelId=self.model_id,
                messages=messages,
                system=[{"text": self.system_prompt}],
                toolConfig={"tools": TOOL_SPECS},
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": 0.1,
                    "topP": 0.9,
                },
            )
            return response
        except ClientError as e:
            logger.error(f"Bedrock API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error calling Bedrock: {e}")
            return None

    async def run_streaming(
        self,
        user_message: str,
        conversation_history: Optional[list[dict[str, Any]]] = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """Run the agent loop with streaming responses."""

        messages = self._build_messages(user_message, conversation_history)
        tool_use_log: list[dict[str, Any]] = []
        rounds = 0

        while rounds < self.max_rounds:
            rounds += 1

            if self.bedrock is None:
                mock_result = await self._mock_response(user_message, tool_use_log)
                yield {"type": "text", "content": mock_result["response"]}
                yield {"type": "complete", "result": mock_result}
                return

            try:
                response = self.bedrock.converse_stream(
                    modelId=self.model_id,
                    messages=messages,
                    system=[{"text": self.system_prompt}],
                    toolConfig={"tools": TOOL_SPECS},
                    inferenceConfig={
                        "maxTokens": settings.bedrock_max_tokens,
                        "temperature": 0.1,
                        "topP": 0.9,
                    },
                )

                collected_text = ""
                tool_uses: list[dict[str, Any]] = []
                current_tool_use: Optional[dict[str, Any]] = None
                stop_reason = "end_turn"

                for event in response.get("stream", []):
                    if "contentBlockStart" in event:
                        start = event["contentBlockStart"].get("start", {})
                        if "toolUse" in start:
                            current_tool_use = {
                                "toolUseId": start["toolUse"]["toolUseId"],
                                "name": start["toolUse"]["name"],
                                "input_json": "",
                            }
                    elif "contentBlockDelta" in event:
                        delta = event["contentBlockDelta"].get("delta", {})
                        if "text" in delta:
                            text_chunk = delta["text"]
                            collected_text += text_chunk
                            yield {"type": "text_delta", "content": text_chunk}
                        elif "toolUse" in delta and current_tool_use:
                            current_tool_use["input_json"] += delta["toolUse"].get("input", "")
                    elif "contentBlockStop" in event:
                        if current_tool_use:
                            tool_input = json.loads(current_tool_use["input_json"] or "{}")
                            tool_uses.append({
                                "toolUseId": current_tool_use["toolUseId"],
                                "name": current_tool_use["name"],
                                "input": tool_input,
                            })
                            current_tool_use = None
                    elif "messageStop" in event:
                        stop_reason = event["messageStop"].get("stopReason", "end_turn")

                if stop_reason == "tool_use" and tool_uses:
                    assistant_content = []
                    if collected_text:
                        assistant_content.append({"text": collected_text})
                    for tu in tool_uses:
                        assistant_content.append({
                            "toolUse": {
                                "toolUseId": tu["toolUseId"],
                                "name": tu["name"],
                                "input": tu["input"],
                            }
                        })

                    messages.append({"role": "assistant", "content": assistant_content})

                    tool_results = []
                    for tu in tool_uses:
                        yield {"type": "tool_start", "tool": tu["name"]}

                        try:
                            result = await execute_tool(tu["name"], tu["input"])
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tu["toolUseId"],
                                    "content": [{"json": result}],
                                }
                            })
                            tool_use_log.append({
                                "round": rounds,
                                "tool": tu["name"],
                                "input": tu["input"],
                                "output": result,
                                "status": "success",
                            })
                            yield {"type": "tool_result", "tool": tu["name"], "result": result}
                        except Exception as e:
                            error_result = {"error": str(e)}
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tu["toolUseId"],
                                    "content": [{"json": error_result}],
                                    "status": "error",
                                }
                            })
                            tool_use_log.append({
                                "round": rounds,
                                "tool": tu["name"],
                                "input": tu["input"],
                                "output": error_result,
                                "status": "error",
                            })

                    messages.append({"role": "user", "content": tool_results})
                else:
                    yield {
                        "type": "complete",
                        "result": {
                            "response": collected_text,
                            "rounds": rounds,
                            "tool_use_log": tool_use_log,
                        },
                    }
                    return

            except Exception as e:
                logger.error(f"Streaming error: {e}")
                yield {"type": "error", "error": str(e)}
                return

        yield {
            "type": "complete",
            "result": {
                "response": "Maximum processing rounds reached.",
                "rounds": rounds,
                "tool_use_log": tool_use_log,
                "max_rounds_reached": True,
            },
        }

    async def _mock_response(
        self, user_message: str, tool_use_log: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Generate a mock response when Bedrock is unavailable.
        Runs actual tools to produce real analysis data."""

        # Extract business name from message
        name = user_message.strip()
        for keyword in ["analyze ", "underwrite ", "review ", "evaluate "]:
            if keyword in name.lower():
                idx = name.lower().index(keyword) + len(keyword)
                name = name[idx:].strip().strip('"').strip("'")
                break

        # Run credit report
        credit_result = await execute_tool("get_credit_report", {"business_name": name})
        tool_use_log.append({
            "round": 1, "tool": "get_credit_report",
            "input": {"business_name": name}, "output": credit_result, "status": "success",
        })

        composite = credit_result.get("composite_score", 0)
        reports = credit_result.get("bureau_reports", [])

        # Run financial analysis
        fin_result = await execute_tool("analyze_financials", {"business_name": name})
        tool_use_log.append({
            "round": 1, "tool": "analyze_financials",
            "input": {"business_name": name}, "output": fin_result, "status": "success",
        })

        summaries = fin_result.get("summaries", [])

        response_text = f"""## Credit Underwriting Analysis: {name}

**Composite Credit Score: {composite}/100**

### Credit Bureau Summary
- Reports pulled from {len(reports)} bureau(s)
- Highest Score: {credit_result.get('highest_score', 'N/A')}
- Lowest Score: {credit_result.get('lowest_score', 'N/A')}

### Financial Summary ({len(summaries)} Year History)
"""
        for s in summaries:
            response_text += f"""
**FY{s.get('fiscal_year', 'N/A')}**: Revenue ${s.get('revenue', 0):,.0f} | EBITDA ${s.get('ebitda', 0):,.0f} | Net Income ${s.get('net_income', 0):,.0f}
"""

        response_text += """
### Recommendation
This analysis was generated in mock mode (Bedrock unavailable). Submit a full loan application through the /applications endpoint to trigger comprehensive AI underwriting analysis including ratios, scorecard, stress test, and covenant generation.

---
*This assessment is generated by an AI credit analyst and must be reviewed by an authorized credit officer before any lending decision is made.*"""

        return {
            "response": response_text,
            "rounds": 1,
            "tool_use_log": tool_use_log,
            "messages": [],
            "mock_mode": True,
        }
