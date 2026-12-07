import React, { useEffect, useState } from 'react';
import { Gamepad2, Gift, Sparkles } from 'lucide-react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');

export default function GameCenter({ token, onLogin }) {
  const [status, setStatus] = useState({ completed: [], points: 0 });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  const [quizAnswer, setQuizAnswer] = useState('');
  const [rewards, setRewards] = useState([]);
  const [myRewards, setMyRewards] = useState([]);

  const headers = { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' };
  const refresh = async () => {
    setLoading(true);
    try {
      const response = await fetch(API_BASE + '/api/games/me', { headers });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Gagal memuat Game Center.');
      setStatus(data);
    } catch (error) { setMessage(error.message); }
    finally { setLoading(false); }
  };
  const loadRewards = async () => {
    try { const response = await fetch(API_BASE + '/api/rewards'); const data = await response.json().catch(() => []); if (response.ok) setRewards(data); } catch { /* Reward catalog remains optional while the API is offline. */ }
  };
  const loadMyRewards = async () => {
    if (!token) return;
    try { const response = await fetch(API_BASE + '/api/customers/me/rewards', { headers: { Authorization: 'Bearer ' + token } }); const data = await response.json().catch(() => []); if (response.ok) setMyRewards(data); } catch { /* Keep the current reward list visible. */ }
  };
  useEffect(() => { loadRewards(); if (token) { refresh(); loadMyRewards(); } else setLoading(false); }, [token]);
  useEffect(() => { setQuizAnswer(''); }, [status.quiz?.id]);

  const play = async (key, endpoint, payload = {}) => {
    setBusy(key); setMessage('');
    try {
      const response = await fetch(API_BASE + endpoint, { method: 'POST', headers, body: JSON.stringify(payload) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Permainan tidak dapat diproses.');
      setMessage(data.message || ('Kamu mendapatkan ' + data.points_awarded + ' poin.'));
      await refresh();
      await loadRewards();
      await loadMyRewards();
    } catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  };

  if (!token) return <section className="section-wrap" style={{ paddingTop: 60, paddingBottom: 80, textAlign: 'center' }}>
    <Gamepad2 size={42}/><h1 className="page-title">ZNB Game Center<span>.</span></h1><p className="page-lead">Login atau daftar untuk bermain dan mengumpulkan poin.</p><button className="dark-cta" onClick={onLogin}>LOGIN / DAFTAR</button>
  </section>;

  const done = (key) => status.completed.includes(key);
  return <section className="section-wrap" style={{ paddingTop: 56, paddingBottom: 80 }}>
    <p className="eyebrow">PLAY · COLLECT · REDEEM</p><h1 className="page-title">ZNB Game Center<span>.</span></h1>
    <p className="page-lead">Selesaikan aktivitas harian untuk mengumpulkan poin member.</p>
    <div className="admin-overview" style={{ marginTop: 28 }}><div><Gift/><small>Total poin member</small><strong>{Number(status.points || 0).toLocaleString('id-ID')}</strong></div><div><Sparkles/><small>Aktivitas selesai hari ini</small><strong>{status.completed.length}/3</strong></div><div><Gamepad2/><small>Reset aktivitas</small><strong>Harian</strong></div></div>
    {loading ? <p className="page-lead">Memuat permainan...</p> : <div className="admin-columns" style={{ marginTop: 28 }}>
      <article className="agent-panel"><p className="eyebrow">GAME 01</p><h2>Daily Check-in</h2><p>Masuk setiap hari dan klaim 5 poin member.</p><button className="dark-cta" disabled={busy !== '' || done('daily_checkin')} onClick={() => play('daily_checkin','/api/games/daily-checkin')}>{done('daily_checkin') ? 'SUDAH DIKLAIM HARI INI' : busy === 'daily_checkin' ? 'MEMPROSES...' : 'KLAIM 5 POIN'}</button></article>
      <article className="agent-panel"><p className="eyebrow">GAME 02</p><h2>Fashion Quiz</h2><p>{status.quiz?.question || 'Memuat pertanyaan harian...'}</p><label>Pilih jawaban<select value={quizAnswer} onChange={e => setQuizAnswer(e.target.value)}><option value="">Pilih jawaban</option>{(status.quiz?.options || []).map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label><button className="dark-cta" disabled={busy !== '' || done('daily_quiz') || !quizAnswer || !status.quiz?.id} onClick={() => play('daily_quiz','/api/games/daily-quiz',{ answer: quizAnswer, question_id: status.quiz.id })}>{done('daily_quiz') ? 'SUDAH DIMAINKAN HARI INI' : busy === 'daily_quiz' ? 'MEMPROSES...' : 'JAWAB KUIS · HINGGA 10 POIN'}</button></article>
      <article className="agent-panel"><p className="eyebrow">GAME 03</p><h2>Lucky Spin</h2><p>Putar roda keberuntungan satu kali sehari. Hadiah 0–20 poin.</p><button className="dark-cta" disabled={busy !== '' || done('lucky_spin')} onClick={() => play('lucky_spin','/api/games/lucky-spin')}>{done('lucky_spin') ? 'SUDAH DIPUTAR HARI INI' : busy === 'lucky_spin' ? 'MEMUTAR...' : 'PUTAR SEKARANG'}</button></article>
    </div>}

    <div style={{ marginTop: 48 }}>
      <p className="eyebrow">MEMBER REWARDS</p><h2 className="page-title" style={{ fontSize: 30 }}>Tukar Poin Jadi Diskon<span>.</span></h2>
      <p className="page-lead">Reward dan nilai diskon ditentukan oleh administrator ZNB Gallery.</p>
      {rewards.length === 0 ? <p className="detail-note">Belum ada reward aktif. Silakan kembali lagi nanti.</p> : <div className="admin-columns">{rewards.map(reward => <article className="agent-panel" key={reward.id}><p className="eyebrow">{reward.points_cost.toLocaleString('id-ID')} POIN</p><h2>{reward.name}</h2><p>{reward.description || 'Reward khusus member ZNB Gallery.'}</p><strong>Diskon {Number(reward.discount_value).toLocaleString('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 })}</strong><p className="detail-note">Sisa kuota: {reward.stock}</p><button className="dark-cta" disabled={busy !== '' || status.points < reward.points_cost || reward.stock <= 0} onClick={() => play('reward-' + reward.id, '/api/rewards/' + reward.id + '/redeem')}>{busy === 'reward-' + reward.id ? 'MENUKAR...' : 'TUKAR REWARD'}</button></article>)}</div>}
    </div>
    <div style={{ marginTop: 40 }}>
      <p className="eyebrow">MY COUPONS</p><h2 className="admin-list-title">Kode Diskon Saya</h2>
      {myRewards.length === 0 ? <p className="detail-note">Belum ada kode diskon yang ditukar.</p> : <div className="admin-product-list">{myRewards.map(item => <article className="admin-order-card" key={item.code}><b>{item.code}</b><strong>Diskon {Number(item.discount_value).toLocaleString('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 })}</strong><small>Status: {item.status} · Berlaku sampai {new Date(item.expires_at).toLocaleDateString('id-ID')}</small><button type="button" onClick={() => navigator.clipboard?.writeText(item.code)}>SALIN KODE</button></article>)}</div>}
    </div>
    {message && <p className="admin-message" role="status" style={{ marginTop: 20 }}>{message}</p>}
    <p className="detail-note">Poin saat ini adalah poin loyalitas internal. Penukaran menjadi diskon atau hadiah akan diaktifkan setelah aturan reward dan nilai poin disepakati toko.</p>
  </section>;
}
