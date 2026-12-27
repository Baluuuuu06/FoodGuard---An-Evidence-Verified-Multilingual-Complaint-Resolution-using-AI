import React, { useState } from 'react';
import { KeyRound, Save, UserCircle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { useToast } from '../../context/ToastContext';
import PasswordInput from '../../components/PasswordInput';
import PageHeader from '../../components/PageHeader';
import AppearanceSettings from '../../components/AppearanceSettings';

export default function ProfileManagement() {
  const { user, setUser } = useAuth();
  const { setTheme, setLang } = useTheme();
  const { addToast } = useToast();

  const [form, setForm] = useState({
    name: user?.name || '',
    phone: user?.phone || '',
    language_pref: user?.language_pref || 'en',
    theme_pref: user?.theme_pref || 'light',
    notify_prefs: user?.notify_prefs || { in_app: true, status_updates: true, evidence_updates: true },
    avatar_url: user?.avatar_url || '',
  });
  const [pwForm, setPwForm] = useState({ currentPassword: '', newPassword: '', confirmPassword: '' });

  const handleAvatar = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 150000) return addToast('Please choose an image under 150 KB for profile avatar.', 'error');
    const reader = new FileReader();
    reader.onload = () => setForm((f) => ({ ...f, avatar_url: reader.result }));
    reader.readAsDataURL(file);
  };

  const saveProfile = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/auth/profile', { method: 'PUT', body: form });
      setUser(res.user);
      setLang(res.user.language_pref);
      setTheme(res.user.theme_pref);
      addToast(res.message, 'success');
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/auth/change-password', { method: 'POST', body: pwForm });
      addToast(res.message, 'success');
      setPwForm({ currentPassword: '', newPassword: '', confirmPassword: '' });
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <PageHeader
        title="Profile & Security Settings"
        description="Manage contact details, language, theme, notification preferences, and password."
      />

      <form onSubmit={saveProfile} className="fg-card p-6 space-y-4">
        <div className="flex items-center gap-4">
          {form.avatar_url ? (
            <img src={form.avatar_url} alt="Avatar" className="w-16 h-16 rounded-full object-cover border border-emerald-500" />
          ) : (
            <div className="w-16 h-16 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-700 flex items-center justify-center">
              <UserCircle className="w-9 h-9" />
            </div>
          )}
          <div>
            <p className="font-bold">{user?.id}</p>
            <p className="text-xs text-slate-500">{user?.email}</p>
            <label className="text-xs text-emerald-600 font-semibold cursor-pointer hover:underline">
              Upload Profile Photo
              <input type="file" accept="image/*" className="hidden" onChange={handleAvatar} />
            </label>
          </div>
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Full Name</label>
            <input className="fg-input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Phone Number</label>
            <input className="fg-input" required pattern="[0-9]{10,15}" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Preferred Interface Language</label>
            <select className="fg-input" value={form.language_pref} onChange={(e) => setForm({ ...form, language_pref: e.target.value })}>
              <option value="en">English</option>
              <option value="te">Telugu (తెలుగు)</option>
              <option value="hi">Hindi (हिन्दी)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Theme Preference</label>
            <select className="fg-input" value={form.theme_pref} onChange={(e) => setForm({ ...form, theme_pref: e.target.value })}>
              <option value="light">Light Theme</option>
              <option value="dark">Dark Theme</option>
            </select>
          </div>
        </div>

        <div className="space-y-2 pt-2">
          <p className="text-xs font-semibold">Notification Preferences</p>
          <div className="flex flex-wrap gap-4 text-xs">
            {[
              ['in_app', 'In-app Alerts'],
              ['status_updates', 'Status Changes'],
              ['evidence_updates', 'Evidence & Investigation Updates'],
            ].map(([key, label]) => (
              <label key={key} className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(form.notify_prefs?.[key])}
                  onChange={(e) => setForm({ ...form, notify_prefs: { ...form.notify_prefs, [key]: e.target.checked } })}
                />
                {label}
              </label>
            ))}
          </div>
        </div>

        <button type="submit" className="fg-btn-primary"><Save className="w-4 h-4" /> Save Profile</button>
      </form>

      <form onSubmit={changePassword} className="fg-card p-6 space-y-4">
        <h2 className="font-bold text-base flex items-center gap-2"><KeyRound className="w-4 h-4 text-emerald-600" /> Change Password</h2>
        <div className="grid sm:grid-cols-3 gap-3">
          <PasswordInput required placeholder="Current password" value={pwForm.currentPassword} onChange={(e) => setPwForm({ ...pwForm, currentPassword: e.target.value })} />
          <PasswordInput required minLength={8} placeholder="New password (min 8)" value={pwForm.newPassword} onChange={(e) => setPwForm({ ...pwForm, newPassword: e.target.value })} />
          <PasswordInput required minLength={8} placeholder="Confirm new password" value={pwForm.confirmPassword} onChange={(e) => setPwForm({ ...pwForm, confirmPassword: e.target.value })} />
        </div>
        <button type="submit" className="fg-btn-secondary">Update Password</button>
      </form>

      <AppearanceSettings />
    </div>
  );
}
