import React from 'react';
import { Sidebar } from '../components/Sidebar';
import { TopbarUserProfile } from '../components/TopbarUserProfile';

export const AdminLayout = ({ title, subtitle, children }) => {
  return (
    <div className="dashboard-layout">
      <Sidebar />
      <div className="dashboard-main">
        {/* Top Header Bar */}
        <header className="dashboard-topbar">
          <div className="topbar-title">
            <h1>{title}</h1>
            {subtitle && <p>{subtitle}</p>}
          </div>

          <div className="topbar-actions">
            <TopbarUserProfile />
          </div>
        </header>

        {/* Dashboard Main Content */}
        <main className="dashboard-body">{children}</main>
      </div>
    </div>
  );
};
