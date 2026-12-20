import React, { useRef, useState } from 'react';
import { Camera, Trash2, Loader2 } from 'lucide-react';
import { authService, resolveMediaUrl } from '../services/authService';
import { useAuth } from '../context/AuthContext';
import { useToast } from './Toast';
import { getInitials } from '../utils/formatters';

export const AvatarUpload = ({
  name,
  avatarUrl,
  variant = 'employee',
  size = 76,
  onAvatarChange
}) => {
  const { updateUser } = useAuth();
  const { addToast } = useToast();
  const fileInputRef = useRef(null);
  const [uploading, setUploading] = useState(false);

  const resolvedUrl = resolveMediaUrl(avatarUrl);

  const handleFileSelected = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    const allowed = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
    if (!allowed.includes(file.type)) {
      addToast('Please select a JPEG, PNG, WEBP, or GIF image.', 'warning');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      addToast('Profile image must be 5 MB or smaller.', 'warning');
      return;
    }

    setUploading(true);
    try {
      const updatedUser = await authService.uploadAvatar(file);
      updateUser({ avatar: updatedUser.avatar });
      if (onAvatarChange) onAvatarChange(updatedUser.avatar);
      addToast('Profile photo updated.', 'success');
    } catch (err) {
      addToast(err.message || 'Failed to upload profile photo.', 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleRemoveAvatar = async (e) => {
    e.stopPropagation();
    if (!resolvedUrl) return;
    setUploading(true);
    try {
      const updatedUser = await authService.deleteAvatar();
      updateUser({ avatar: updatedUser.avatar || null });
      if (onAvatarChange) onAvatarChange(updatedUser.avatar || null);
      addToast('Profile photo removed.', 'info');
    } catch (err) {
      addToast(err.message || 'Failed to remove profile photo.', 'error');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
      <div
        className={`profile-large-avatar ${variant}`}
        style={{
          width: size,
          height: size,
          overflow: 'hidden',
          padding: 0,
          cursor: uploading ? 'wait' : 'pointer',
          position: 'relative',
          borderRadius: '50%'
        }}
        onClick={() => !uploading && fileInputRef.current?.click()}
        title="Click to upload profile photo"
      >
        {resolvedUrl ? (
          <img
            src={resolvedUrl}
            alt={name || 'Profile'}
            style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
          />
        ) : (
          getInitials(name || 'User')
        )}

        {uploading && (
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: 'rgba(15, 23, 42, 0.55)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff'
            }}
          >
            <Loader2 size={20} className="spin" />
          </div>
        )}
      </div>

      <button
        type="button"
        onClick={() => !uploading && fileInputRef.current?.click()}
        disabled={uploading}
        aria-label="Upload profile photo"
        title="Change photo"
        style={{
          position: 'absolute',
          right: -2,
          bottom: -2,
          width: 28,
          height: 28,
          borderRadius: '50%',
          border: '2px solid #ffffff',
          background: '#059669',
          color: '#ffffff',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          cursor: uploading ? 'wait' : 'pointer',
          boxShadow: '0 2px 6px rgba(15, 23, 42, 0.2)'
        }}
      >
        <Camera size={13} />
      </button>

      {resolvedUrl && !uploading && (
        <button
          type="button"
          onClick={handleRemoveAvatar}
          aria-label="Remove profile photo"
          title="Remove photo"
          style={{
            position: 'absolute',
            left: -2,
            bottom: -2,
            width: 24,
            height: 24,
            borderRadius: '50%',
            border: '2px solid #ffffff',
            background: '#ef4444',
            color: '#ffffff',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            cursor: 'pointer',
            boxShadow: '0 2px 6px rgba(15, 23, 42, 0.2)'
          }}
        >
          <Trash2 size={11} />
        </button>
      )}

      <input
        ref={fileInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/gif"
        onChange={handleFileSelected}
        style={{ display: 'none' }}
      />
    </div>
  );
};
