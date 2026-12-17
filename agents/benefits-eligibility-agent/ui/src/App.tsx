import React, { useState } from 'react';
import Layout from './components/Layout';
import ApplicationWizard from './components/ApplicationWizard';
import EligibilityResults from './components/EligibilityResults';
import IncomeWorksheet from './components/IncomeWorksheet';
import HouseholdComposition from './components/HouseholdComposition';
import VerificationChecklist from './components/VerificationChecklist';
import CaseManager from './components/CaseManager';
import BenefitSummary from './components/BenefitSummary';
import ProgramAnalytics from './components/ProgramAnalytics';
import AuditLog from './components/AuditLog';

type View =
  | 'applications'
  | 'eligibility'
  | 'income'
  | 'household'
  | 'verifications'
  | 'cases'
  | 'benefits'
  | 'analytics'
  | 'audit';

export default function App() {
  const [view, setView] = useState<View>('applications');

  const renderView = () => {
    switch (view) {
      case 'applications':
        return <ApplicationWizard />;
      case 'eligibility':
        return <EligibilityResults />;
      case 'income':
        return <IncomeWorksheet />;
      case 'household':
        return <HouseholdComposition />;
      case 'verifications':
        return <VerificationChecklist />;
      case 'cases':
        return <CaseManager />;
      case 'benefits':
        return <BenefitSummary />;
      case 'analytics':
        return <ProgramAnalytics />;
      case 'audit':
        return <AuditLog />;
      default:
        return <ApplicationWizard />;
    }
  };

  return (
    <Layout currentView={view} onNavigate={setView}>
      {renderView()}
    </Layout>
  );
}
