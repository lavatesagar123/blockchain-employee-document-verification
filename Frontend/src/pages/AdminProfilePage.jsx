import React, { useState, useEffect, useCallback } from 'react';
import { AdminLayout } from '../layouts/AdminLayout';
import { useAuth } from '../context/AuthContext';
import { authService } from '../services/authService';
import { AvatarUpload } from '../components/AvatarUpload';
import { StatusBadge } from '../components/StatusBadge';
import { LoadingState } from '../components/LoadingState';
import { ErrorState } from '../components/ErrorState';
import { Modal } from '../components/Modal';
import { FormField } from '../components/FormField';
import { useToast } from '../components/Toast';
import {
  Mail,
  ShieldCheck,
  Edit2,
  User,
  Calendar,
  KeyRound
} from 'lucide-react';
import '../styles/dashboard.css';

export const AdminProfilePage = () => {
  const { user, updateUser } = useAuth();
  const { addToast } = useToast();

  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editForm, setEditForm] = useState({ name: '', email: '', username: '' });
  const [saving, setSaving] = useState(false);

  const [passwordModalOpen, setPasswordModalOpen] = useState(false);
  const [passwordForm, setPasswordForm] = useState({ current_password: '', new_password: '' });
  const [savingPassword, setSavingPassword] = useState(false);

  const fetchProfile = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await authService.getAdminProfile();
      setProfile(data);
      updateUser({ name: data.name, email: data.email, username: data.username, avatar: data.avatar });
    } catch (err) {
      if (user) {
        setProfile(user);
      } else {
        setError(err.message || 'Unable to load admin profile.');
      }
    } finally {
      setLoading(false);
    }
  }, [user, updateUser]);

  useEffect(() => {
    fetchProfile();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleOpenEdit = () => {
    if (!profile) return;
    setEditForm({
      name: profile.name || '',
      email: profile.email || '',
      username: profile.username || ''
    });
    setEditModalOpen(true);
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await authService.updateAdminProfile(editForm);
      setProfile(updated);
      updateUser({ name: updated.name, email: updated.email, username: updated.username, avatar: updated.avatar });
      addToast('Admin profile updated successfully.', 'success');
      setEditModalOpen(false);
    } catch (err) {
      addToast(err.message || 'Failed to update profile.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    if (!passwordForm.current_password || !passwordForm.new_password) {
      addToast('Both current and new password are required.', 'warning');
      return;
    }
    setSavingPassword(true);
    try {
      await authService.updateAdminProfile(passwordForm);
      addToast('Password changed successfully.', 'success');
      setPasswordForm({ current_password: '', new_password: '' });
      setPasswordModalOpen(false);
    } catch (err) {
      addToast(err.message || 'Failed to change password.', 'error');
    } finally {
      setSavingPassword(false);
    }
  };

  const displayName = profile?.name || user?.name || 'Platform Administrator';
  const joinedLabel = profile?.date_joined
    ? new Date(profile.date_joined).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    : '—';

  return (
    <AdminLayout
      title="Admin Profile"
      subtitle="Manage your administrator account and profile photo"
    >
      {loading ? (
        <LoadingState message="Loading admin profile..." />
      ) : error ? (
        <ErrorState title="Unable to Load Profile" message={error} onRetry={fetchProfile} />
      ) : profile ? (
        <div className="animate-fade-in">
          {/* Profile Card */}
          <div className="profile-overview-card">
            <div className="profile-main-info">
              <AvatarUpload
                name={displayName}
                avatarUrl={profile.avatar ?? user?.avatar}
                variant="superadmin"
                onAvatarChange={(avatar) => setProfile((prev) => ({ ...prev, avatar }))}
              />
              <div className="profile-text">
                <h2>{displayName}</h2>
                <p>Platform Administrator • {profile.email}</p>
                <div style={{ marginTop: '0.45rem', display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                  <StatusBadge status={profile.status || 'active'} />
                  <span className="badge badge-neutral font-mono">
                    @{profile.username || 'admin'}
                  </span>
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={() => setPasswordModalOpen(true)}
                className="btn btn-secondary btn-sm"
              >
                <KeyRound size={14} />
                <span>Change Password</span>
              </button>
              <button
                type="button"
                onClick={handleOpenEdit}
                className="btn btn-outline-emerald btn-sm"
              >
                <Edit2 size={14} />
                <span>Edit Profile</span>
              </button>
            </div>
          </div>

          {/* Account Details Panel */}
          <div className="content-card-panel">
            <div className="panel-header-row">
              <h3 style={{ margin: 0, fontSize: '1.15rem' }}>Administrator Account Details</h3>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#059669', fontSize: '0.85rem', fontWeight: 600 }}>
                <ShieldCheck size={16} /> Super Admin Access
              </div>
            </div>

            <div style={{ padding: '2rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1.75rem' }}>
              <div className="form-group">
                <label>FULL NAME</label>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '1.05rem', fontWeight: 600, color: '#0f172a' }}>
                  <User size={16} color="#64748b" /> {displayName}
                </div>
              </div>

              <div className="form-group">
                <label>USERNAME</label>
                <div style={{ fontSize: '1.05rem', fontFamily: 'var(--font-mono)', fontWeight: 600, color: '#0ea5e9' }}>
                  {profile.username || '—'}
                </div>
              </div>

              <div className="form-group">
                <label>EMAIL ADDRESS</label>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', color: '#0f172a' }}>
                  <Mail size={16} color="#64748b" /> {profile.email}
                </div>
              </div>

              <div className="form-group">
                <label>ACCOUNT CREATED</label>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', color: '#0f172a' }}>
                  <Calendar size={16} color="#64748b" /> {joinedLabel}
                </div>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {/* Edit Profile Modal */}
      <Modal
        isOpen={editModalOpen}
        onClose={() => setEditModalOpen(false)}
        title="Edit Admin Profile"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setEditModalOpen(false)} disabled={saving}>
              Cancel
            </button>
            <button type="button" className="btn btn-primary" onClick={handleSaveEdit} disabled={saving}>
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </>
        }
      >
        <form onSubmit={handleSaveEdit}>
          <FormField
            label="Full Name"
            name="name"
            value={editForm.name}
            onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
            required
          />
          <FormField
            label="Username"
            name="username"
            value={editForm.username}
            onChange={(e) => setEditForm({ ...editForm, username: e.target.value })}
            required
          />
          <FormField
            label="Email Address"
            name="email"
            type="email"
            value={editForm.email}
            onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
            required
          />
        </form>
      </Modal>

      {/* Change Password Modal */}
      <Modal
        isOpen={passwordModalOpen}
        onClose={() => setPasswordModalOpen(false)}
        title="Change Password"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setPasswordModalOpen(false)} disabled={savingPassword}>
              Cancel
            </button>
            <button type="button" className="btn btn-primary" onClick={handleChangePassword} disabled={savingPassword}>
              {savingPassword ? 'Updating...' : 'Update Password'}
            </button>
          </>
        }
      >
        <form onSubmit={handleChangePassword}>
          <FormField
            label="Current Password"
            name="current_password"
            type="password"
            value={passwordForm.current_password}
            onChange={(e) => setPasswordForm({ ...passwordForm, current_password: e.target.value })}
            required
          />
          <FormField
            label="New Password"
            name="new_password"
            type="password"
            value={passwordForm.new_password}
            onChange={(e) => setPasswordForm({ ...passwordForm, new_password: e.target.value })}
            required
          />
        </form>
      </Modal>
    </AdminLayout>
  );
};
