import { useState } from 'react';

const BASE_URL = 'http://localhost:8000'; // Make sure this connects properly

export default function LoginPage({ onLogin }) {
    const [mode, setMode] = useState('login');   // 'login' | 'signup'
    const [form, setForm] = useState({ name: '', email: '', password: '', role: 'student' });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true); setError('');
        try {
            const endpoint = mode === 'signup' ? '/auth/signup' : '/auth/token';
            const res = await fetch(`${BASE_URL}${endpoint}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(form),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || 'Auth failed');
            localStorage.setItem('edumorph_token', data.access_token);
            localStorage.setItem('edumorph_user_id', data.user.id);
            localStorage.setItem('edumorph_role', data.user.role);
            localStorage.setItem('edumorph_user_name', data.user.name);
            onLogin(data.user);
        } catch (e) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-purple-50 p-4">
            <div className="bg-white rounded-2xl shadow-xl p-8 w-full max-w-md">
                <h1 className="text-3xl font-black text-center bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent mb-2">
                    EduMorph+
                </h1>
                <p className="text-center text-gray-400 text-sm mb-8">AI-Powered Learning Ecosystem</p>

                <div className="flex rounded-xl bg-gray-100 p-1 mb-6">
                    {['login', 'signup'].map(m => (
                        <button key={m} onClick={() => setMode(m)} type="button"
                            className={`flex-1 py-2 rounded-lg text-sm font-semibold transition-all ${mode === m ? 'bg-white shadow text-gray-800' : 'text-gray-400'}`}>
                            {m === 'login' ? 'Sign In' : 'Sign Up'}
                        </button>
                    ))}
                </div>

                <form onSubmit={handleSubmit} className="space-y-4">
                    {mode === 'signup' && (
                        <>
                            <input required placeholder="Full Name" value={form.name}
                                onChange={e => setForm({...form, name: e.target.value})}
                                className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none" />
                            <select value={form.role} onChange={e => setForm({...form, role: e.target.value})}
                                className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none">
                                <option value="student">🎓 Student</option>
                                <option value="teacher">🏫 Teacher</option>
                            </select>
                        </>
                    )}
                    <input required type="email" placeholder="Email" value={form.email}
                        onChange={e => setForm({...form, email: e.target.value})}
                        className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none" />
                    <input required type="password" placeholder="Password" value={form.password}
                        onChange={e => setForm({...form, password: e.target.value})}
                        className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none" />
                    {error && <p className="text-red-500 text-xs">{error}</p>}
                    <button type="submit" disabled={loading}
                        className="w-full py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-xl font-bold hover:opacity-90 disabled:opacity-50 transition-all">
                        {loading ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create Account'}
                    </button>
                </form>
            </div>
        </div>
    );
}
