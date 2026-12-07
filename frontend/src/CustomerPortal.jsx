import React, { useEffect, useState } from 'react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');

export default function CustomerPortal({ token, customer, onAuthenticated, onLogout }) {
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ username: '', password: '', full_name: '', phone: '', email: '' });
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [orders, setOrders] = useState([]);
  const [ordersLoading, setOrdersLoading] = useState(false);

  useEffect(() => {
    if (!token) return;
    setOrdersLoading(true);
    fetch(API_BASE + '/api/customers/me/orders', { headers: { Authorization: 'Bearer ' + token } })
      .then(async response => { const data = await response.json().catch(() => ({})); if (!response.ok) throw new Error(data.detail || 'Riwayat pesanan gagal dimuat.'); return data; })
      .then(setOrders)
      .catch(error => setMessage(error.message))
      .finally(() => setOrdersLoading(false));
  }, [token]);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setMessage('');
    try {
      const endpoint = mode === 'register' ? '/api/customers/register' : '/api/customers/login';
      const payload = mode === 'register' ? form : { username: form.username, password: form.password };
      const response = await fetch(API_BASE + endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Autentikasi gagal.');
      onAuthenticated(data.access_token, data.customer);
      setMessage(mode === 'register' ? 'Akun berhasil dibuat.' : 'Berhasil masuk.');
    } catch (error) {
      setMessage(error.message || 'Tidak dapat menghubungi server.');
    } finally {
      setBusy(false);
    }
  };

  if (token && customer) return <section className="section-wrap" style={{ maxWidth: 760, margin: '0 auto', paddingTop: 56, paddingBottom: 80 }}>
    <p className="eyebrow">ZNB MEMBER ACCOUNT</p><h1 className="page-title">Halo, {customer.full_name}<span>.</span></h1>
    <div className="tracking-result" style={{ marginTop: 28 }}>
      <p>Username: <strong>{customer.username}</strong></p>
      <p>Nomor WhatsApp: <strong>{customer.phone || '-'}</strong></p>
      <p>Email: <strong>{customer.email || '-'}</strong></p>
      <p>Saldo poin: <strong>{Number(customer.points || 0).toLocaleString('id-ID')} poin</strong></p>
      <p className="detail-note">Poin dapat dikumpulkan melalui Game Center dan akan dikembangkan menjadi reward belanja.</p>
    </div>
    <div style={{ marginTop: 36 }}>
      <p className="eyebrow">ORDER HISTORY</p><h2 className="admin-list-title">Riwayat Pesanan</h2>
      {ordersLoading ? <p className="page-lead">Memuat riwayat...</p> : orders.length === 0 ? <p className="page-lead">Belum ada pesanan yang terhubung ke akun ini.</p> : <div className="admin-product-list">{orders.map(order => <article className="admin-order-card" key={order.order_number}><b>{order.order_number}</b><small>{new Date(order.created_at).toLocaleString('id-ID')}</small><strong>{Number(order.total).toLocaleString('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 })}</strong>{order.discount_amount > 0 && <small>Diskon reward: -{Number(order.discount_amount).toLocaleString('id-ID')}</small>}<small>Status pesanan: {order.order_status} · Pembayaran: {order.payment_status}</small><small>Pengiriman: {order.shipping_courier || 'Belum ditentukan'} · Resi: {order.tracking_number || '-'}</small></article>)}</div>}
    </div>
    <button className="dark-cta" onClick={onLogout}>KELUAR DARI AKUN</button>
  </section>;

  return <section className="section-wrap" style={{ maxWidth: 620, margin: '0 auto', paddingTop: 56, paddingBottom: 80 }}>
    <p className="eyebrow">ZNB MEMBER ACCOUNT</p><h1 className="page-title">{mode === 'register' ? 'Buat Akun' : 'Selamat Datang'}<span>.</span></h1>
    <p className="page-lead">Gunakan username untuk masuk dan mengelola pengalaman belanjamu.</p>
    <form className="checkout-form" onSubmit={submit}>
      <label>Username<input required minLength="4" maxLength="40" pattern="[A-Za-z0-9_]+" autoComplete="username" value={form.username} onChange={e => setForm({ ...form, username: e.target.value })} placeholder="Contoh: znbmember01" /></label>
      <label>Password<input required type="password" minLength={mode === 'register' ? 8 : 1} maxLength="128" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} placeholder={mode === 'register' ? 'Minimal 8 karakter' : 'Password akun'} /></label>
      {mode === 'register' && <>
        <label>Nama lengkap<input required minLength="2" maxLength="160" value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })} /></label>
        <label>Nomor WhatsApp<input required type="tel" minLength="8" maxLength="30" value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} placeholder="08xxxxxxxxxx" /></label>
        <label>Email (opsional)<input type="email" maxLength="180" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} /></label>
      </>}
      <button className="dark-cta" type="submit" disabled={busy}>{busy ? 'MEMPROSES...' : mode === 'register' ? 'DAFTAR AKUN' : 'LOGIN'}</button>
      {message && <p className="admin-message" role="status">{message}</p>}
    </form>
    <p className="detail-note" style={{ marginTop: 20 }}>{mode === 'register' ? 'Sudah memiliki akun?' : 'Belum memiliki akun?'} <button className="text-link" onClick={() => { setMode(mode === 'register' ? 'login' : 'register'); setMessage(''); }}>{mode === 'register' ? 'Login di sini' : 'Daftar sekarang'}</button></p>
  </section>;
}
