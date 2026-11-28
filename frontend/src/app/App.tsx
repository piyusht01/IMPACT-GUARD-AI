import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { ApprovalCentrePage } from "../pages/ApprovalCentre/ApprovalCentrePage";
import { ChangeHistoryPage } from "../pages/ChangeHistory/ChangeHistoryPage";
import { ChangeImpactPage } from "../pages/ChangeImpact/ChangeImpactPage";
import { ConnectProjectPage } from "../pages/ConnectProject/ConnectProjectPage";
import { DashboardPage } from "../pages/Dashboard/DashboardPage";
import { DependencyMapPage } from "../pages/DependencyMap/DependencyMapPage";
import { LandingPage } from "../pages/Landing/LandingPage";
import { LiveMonitoringPage } from "../pages/LiveMonitoring/LiveMonitoringPage";
import { ProjectAnalysisPage } from "../pages/ProjectAnalysis/ProjectAnalysisPage";
import { RepairCentrePage } from "../pages/RepairCentre/RepairCentrePage";
import { SettingsPage } from "../pages/Settings/SettingsPage";
import { ProjectProvider } from "../store/ProjectContext";

export function App() {
  return (
    <ProjectProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route element={<DashboardLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/connect" element={<ConnectProjectPage />} />
            <Route path="/analysis" element={<ProjectAnalysisPage />} />
            <Route path="/dependencies" element={<DependencyMapPage />} />
            <Route path="/impact" element={<ChangeImpactPage />} />
            <Route path="/monitoring" element={<LiveMonitoringPage />} />
            <Route path="/repairs" element={<RepairCentrePage />} />
            <Route path="/repairs/:repairId" element={<RepairCentrePage />} />
            <Route path="/approvals" element={<ApprovalCentrePage />} />
            <Route path="/history" element={<ChangeHistoryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ProjectProvider>
  );
}

export default App;
