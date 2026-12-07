import React, { useEffect, useState } from 'react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');
const emptyForm = { name: '', description: '', points_cost: 50, discount_value: 10000, stock: 10, is_active: true };

export default function RewardAdmin({ token }) {
  const [rewards, setRewards] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      const response = await fetch(API_BASE + '/api/admin/rewards', { headers: { Authorization: 'Bearer ' + token } });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Gagal memuat reward.');
      setRewards(data);
    } catch (error) { setMessage(error.message); }
  };
  useEffect(() => { if (token) load(); }, [token]);

  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setMessage('');
    try {
      const response = await fetch(API_BASE + (editingId ? '/api/admin/rewards/' + editingId : '/api/admin/rewards'), {
        method: editingId ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
        body: JSON.stringify({ ...form, points_cost: Number(form.points_cost), discount_value: Number(form.discount_value), stock: Number(form.stock) }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Reward gagal disimpan.');
      setMessage(editingId ? 'Reward berhasil diperbarui.' : 'Reward berhasil dibuat.');
      setForm(emptyForm); setEditingId(null); await load();
    } catch (error) { setMessage(error.message); }
    finally { setBusy(false); }
  };

  const edit = (reward) => {
    setEditingId(reward.id);
    setForm({ name: reward.name, description: reward.description || '', points_cost: reward.points_cost, discount_value: reward.discount_value, stock: reward.stock, is_active: reward.is_active });
  };

  return <section style={{ marginTop: 48 }}>
    <div className="admin-list-heading"><h2 className="admin-list-title">Pengaturan Member Rewards</h2><button type="button" onClick={load}>Refresh reward</button></div>
    <div className="admin-columns">
      <form className="admin-form" onSubmit={submit}>
        <h3>{editingId ? 'Edit reward' : 'Buat reward baru'}</h3>
        <label>Nama reward<input required minLength="2" maxLength="120" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} /></label>
        <label>Deskripsi<textarea rows="2" maxLength="500" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label>
        <div className="admin-form-row"><label>Biaya poin<input required type="number" min="1" value={form.points_cost} onChange={e => setForm({ ...form, points_cost: e.target.value })} /></label><label>Nilai diskon (Rp)<input required type="number" min="1" value={form.discount_value} onChange={e => setForm({ ...form, discount_value: e.target.value })} /></label></div>
        <label>Stok reward<input required type="number" min="0" value={form.stock} onChange={e => setForm({ ...form, stock: e.target.value })} /></label>
        <label><input type="checkbox" checked={form.is_active} onChange={e => setForm({ ...form, is_active: e.target.checked })} /> Aktif ditampilkan di Game Center</label>
        <button className="dark-cta" type="submit" disabled={busy}>{busy ? 'MENYIMPAN...' : editingId ? 'SIMPAN PERUBAHAN' : 'BUAT REWARD'}</button>
        {editingId && <button type="button" className="back-link" onClick={() => { setEditingId(null); setForm(emptyForm); }}>BATAL EDIT</button>}
        {message && <p className="admin-message">{message}</p>}
      </form>
      <div className="admin-product-list">{rewards.map(reward => <article className="admin-order-card" key={reward.id}><b>{reward.name}</b><small>{reward.points_cost} poin · Diskon Rp {Number(reward.discount_value).toLocaleString('id-ID')} · Stok {reward.stock}</small><small>Status: {reward.is_active ? 'Aktif' : 'Nonaktif'}</small><button type="button" onClick={() => edit(reward)}>Edit reward</button></article>)}</div>
    </div>
  </section>;
}
