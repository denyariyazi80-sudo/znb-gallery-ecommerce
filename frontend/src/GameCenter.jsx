import React, { useEffect, useState } from 'react';
import { Gamepad2, Gift, Sparkles } from 'lucide-react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\\/+$/, '');

export default function GameCenter({ token, onLogin }) {
  const [status, setStatus] = useState({ completed: [], points: 0 });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  const [quizAnswer, setQuizAnswer] = useState('');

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
  useEffect(() => { if (token) refresh(); else setLoading(false); }, [token]);

  const play = async (key, endpoint, payload = {}) => {
    setBusy(key); setMessage('');
    try {
      const response = await fetch(API_BASE + endpoint, { method: 'POST', headers, body: JSON.stringify(payload) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Permainan tidak dapat diproses.');
      setMessage(data.message || ('Kamu mendapatkan ' + data.points_awarded + ' poin.'));
      await refresh();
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
      <article className="agent-panel"><p className="eyebrow">GAME 02</p><h2>Fashion Quiz</h2><p>Aksesori yang umum digunakan untuk menutup kepala disebut?</p><label>Pilih jawaban<select value={quizAnswer} onChange={e => setQuizAnswer(e.target.value)}><option value="">Pilih jawaban</option><option value="hijab">Hijab</option><option value="belt">Ikat pinggang</option><option value="bracelet">Gelang</option></select></label><button className="dark-cta" disabled={busy !== '' || done('daily_quiz') || !quizAnswer} onClick={() => play('daily_quiz','/api/games/daily-quiz',{ answer: quizAnswer })}>{done('daily_quiz') ? 'SUDAH DIMAINKAN HARI INI' : busy === 'daily_quiz' ? 'MEMPROSES...' : 'JAWAB KUIS · HINGGA 10 POIN'}</button></article>
      <article className="agent-panel"><p className="eyebrow">GAME 03</p><h2>Lucky Spin</h2><p>Putar roda keberuntungan satu kali sehari. Hadiah 0–20 poin.</p><button className="dark-cta" disabled={busy !== '' || done('lucky_spin')} onClick={() => play('lucky_spin','/api/games/lucky-spin')}>{done('lucky_spin') ? 'SUDAH DIPUTAR HARI INI' : busy === 'lucky_spin' ? 'MEMUTAR...' : 'PUTAR SEKARANG'}</button></article>
    </div>}
    {message && <p className="admin-message" role="status" style={{ marginTop: 20 }}>{message}</p>}
    <p className="detail-note">Poin saat ini adalah poin loyalitas internal. Penukaran menjadi diskon atau hadiah akan diaktifkan setelah aturan reward dan nilai poin disepakati toko.</p>
  </section>;
}
