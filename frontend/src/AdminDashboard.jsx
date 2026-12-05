import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Bot, Package, ShoppingBag, Sparkles, RefreshCw } from 'lucide-react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const initialForm = { name: '', category: 'Abaya', price: '', stock: '', image_url: '', description: '', sizes: '', colors: '', tag: 'PRODUK BARU' };
const toProduct = (item) => ({ ...item, image: item.image_url || item.image || '' });
const toPayload = (form) => ({ ...form, price: Number(form.price), stock: Number(form.stock || 0), image_url: form.image_url || null });

export default function AdminDashboard() {
  const [products, setProducts] = useState([]);
  const [form, setForm] = useState(initialForm);
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const loadProducts = async () => {
    setLoading(true);
    try {
      const response = await fetch(API_BASE + '/api/products');
      if (!response.ok) throw new Error('API mengembalikan HTTP ' + response.status);
      const data = await response.json();
      setProducts(data.map(toProduct));
      setMessage('Terhubung ke database ZNB Gallery.');
    } catch (error) {
      setMessage('Belum dapat terhubung ke API. Periksa backend dan VITE_API_BASE_URL. ' + error.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadProducts(); }, []);

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setMessage('');
    try {
      const response = await fetch(API_BASE + '/api/products', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(toPayload(form)),
      });
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.detail ? JSON.stringify(detail.detail) : 'HTTP ' + response.status);
      }
      const created = await response.json();
      setProducts((current) => [toProduct(created), ...current]);
      setForm(initialForm);
      setMessage('Produk berhasil disimpan ke database server.');
    } catch (error) {
      setMessage('Gagal menyimpan produk: ' + error.message);
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id) => {
    if (!window.confirm('Hapus produk ini dari database?')) return;
    try {
      const response = await fetch(API_BASE + '/api/products/' + id, { method: 'DELETE' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      setProducts((current) => current.filter((item) => item.id !== id));
      setMessage('Produk berhasil dihapus dari database.');
    } catch (error) {
      setMessage('Gagal menghapus produk: ' + error.message);
    }
  };

  return <section className="admin-page section-wrap">
    <p className="eyebrow">ZNB GALLERY MANAGEMENT</p>
    <h1 className="page-title">Admin Dashboard<span>.</span></h1>
    <p className="page-lead">Pusat pengelolaan toko dan sumber data untuk MAI Agentic Commerce.</p>
    <div className="admin-overview">
      <div><Package /><small>Produk di database</small><strong>{products.length}</strong></div>
      <div><ShoppingBag /><small>Area operasional</small><strong>Pesanan & stok</strong></div>
      <div><Bot /><small>AI Agent Workspace</small><strong>Kerangka modul</strong></div>
    </div>
    <div className="admin-columns">
      <form className="admin-form" onSubmit={save}>
        <h2>Input data produk</h2>
        <label>Nama produk<input required minLength="2" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Contoh: Abaya Premium" /></label>
        <label>Kategori<select value={form.category} onChange={e => setForm({ ...form, category: e.target.value })}>{['Abaya','Kaftan','Gamis','Setelan Muslimah','Hijab','Mukena'].map(x => <option key={x}>{x}</option>)}</select></label>
        <div className="admin-form-row"><label>Harga (Rp)<input required type="number" min="0" value={form.price} onChange={e => setForm({ ...form, price: e.target.value })} /></label><label>Stok<input type="number" min="0" value={form.stock} onChange={e => setForm({ ...form, stock: e.target.value })} /></label></div>
        <label>URL foto produk<input value={form.image_url} onChange={e => setForm({ ...form, image_url: e.target.value })} placeholder="URL foto produk" /></label>
        <div className="admin-form-row"><label>Ukuran<input value={form.sizes} onChange={e => setForm({ ...form, sizes: e.target.value })} placeholder="S, M, L, XL" /></label><label>Warna<input value={form.colors} onChange={e => setForm({ ...form, colors: e.target.value })} placeholder="Hitam, Mocca..." /></label></div>
        <label>Deskripsi produk<textarea rows="4" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} placeholder="Bahan, detail, ukuran, keunggulan produk" /></label>
        <button className="dark-cta" type="submit" disabled={saving}>{saving ? 'MENYIMPAN...' : 'SIMPAN KE DATABASE'} <Plus size={15} /></button>
        {message && <p className="admin-message">{message}</p>}
      </form>
      <div className="agent-panel">
        <p className="eyebrow">MAI AGENTIC COMMERCE</p><Bot size={30} />
        <h2>AI Agent Workspace</h2>
        <p>Modul ini berada di Admin Dashboard. Agen AI akan menggunakan data produk dan operasional toko yang dikelola di sini.</p>
        <div className="agent-module"><Sparkles /><span><b>Product Knowledge</b><small>Nama, foto, deskripsi, ukuran, warna, harga, dan stok</small></span></div>
        <div className="agent-module"><Bot /><span><b>Sales & Customer Agent</b><small>Menjawab pertanyaan produk dan membantu calon pembeli</small></span></div>
        <div className="agent-module"><Sparkles /><span><b>Content & Affiliate Agent</b><small>Ide konten busana muslimah dan riset kreator affiliate</small></span></div>
        <div className="agent-module"><Package /><span><b>Performance Agent</b><small>Analisis pesanan, produk populer, dan kampanye</small></span></div>
        <span className="module-status">Kerangka modul · koneksi AI akan dibuat setelah data operasional siap</span>
      </div>
    </div>
    <div className="admin-list-heading"><h2 className="admin-list-title">Katalog dari database server</h2><button onClick={loadProducts}><RefreshCw size={14}/> Refresh</button></div>
    {loading ? <p className="page-lead">Memuat produk...</p> : products.length === 0 ? <p className="page-lead">Belum ada produk di database.</p> : <div className="admin-product-list">{products.map(item => <div key={item.id}><img src={item.image || 'https://amirahboutique.com/cdn/shop/files/210BF45C-7E9D-4068-83FE-3497B5A36359.jpg?v=1739832734'} alt={item.name} /><span><b>{item.name}</b><small>{item.category} · Rp {Number(item.price).toLocaleString('id-ID')} · Stok {item.stock}</small></span><button onClick={() => remove(item.id)}><Trash2 size={14} /> Hapus</button></div>)}</div>}
    <p className="detail-note">Prototipe integrasi API. Belum ada login admin; jangan publikasikan endpoint pengelolaan sebelum autentikasi dan pembatasan akses diaktifkan.</p>
  </section>;
}
