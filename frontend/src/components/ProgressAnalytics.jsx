import { useState, useEffect } from 'react';
import KnowledgeRadar from './KnowledgeRadar';
import ExamReadinessBar from './ExamReadinessBar';
import StudyPathPlanner from './StudyPathPlanner';
import PeerBenchmark from './PeerBenchmark';
import { getUserMastery, getExamReadiness, getQuizHistory, getPeerBenchmarks } from '../api/ragApi';

// Hardcoded for Phase 3 (no auth yet — pull from localStorage or env)
const USER_ID = localStorage.getItem('edumorph_user_id') || '';

export default function ProgressAnalytics({ coachName, onBack }) {
    const [mastery, setMastery]       = useState([]);
    const [readiness, setReadiness]   = useState(0);
    const [history, setHistory]       = useState([]);
    const [benchmarks, setBenchmarks] = useState([]);
    const [loading, setLoading]       = useState(true);

    useEffect(() => {
        if (!USER_ID) { setLoading(false); return; }
        Promise.all([
            getUserMastery(USER_ID),
            getExamReadiness(USER_ID),
            getQuizHistory(USER_ID),
            getPeerBenchmarks(USER_ID),
        ]).then(([m, r, h, b]) => {
            setMastery(m.mastery || []);
            setReadiness(r.exam_readiness_pct || 0);
            setHistory(h.history || []);
            setBenchmarks(b.benchmarks || []);
        }).catch(console.error)
          .finally(() => setLoading(false));
    }, []);

    if (!USER_ID) return (
        <div className="text-center py-16 text-gray-500">
            <p className="text-lg font-semibold mb-2">No User ID configured</p>
            <p className="text-sm">Set <code className="bg-gray-100 px-1 rounded">DEFAULT_USER_ID</code> in your <code>.env</code> to see analytics.</p>
        </div>
    );

    if (loading) return (
        <div className="flex justify-center items-center h-48">
            <div className="w-8 h-8 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin" />
        </div>
    );

    return (
        <div className="space-y-6 pb-10">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-gray-900">📊 Progress Analytics</h1>
                    {coachName && <p className="text-sm text-gray-500 mt-0.5">Workspace: {coachName}</p>}
                </div>
                <button onClick={onBack} className="text-sm text-gray-500 hover:text-gray-700">← Back</button>
            </div>

            {/* Top row: Radar + Readiness */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="md:col-span-2"><KnowledgeRadar mastery={mastery} /></div>
                <div><ExamReadinessBar score={readiness} /></div>
            </div>

            {/* Quiz history table */}
            {history.length > 0 && (
                <div className="bg-white rounded-xl border border-gray-200 p-5">
                    <h3 className="font-bold text-gray-800 mb-4">🗂️ Recent Quiz History</h3>
                    <div className="space-y-2">
                        {history.slice(0, 8).map((h, i) => (
                            <div key={i} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                                <div>
                                    <p className="font-semibold text-sm text-gray-800">{h.topic || 'General Quiz'}</p>
                                    <p className="text-xs text-gray-400">{new Date(h.taken_at).toLocaleDateString()}</p>
                                </div>
                                <span className={`text-lg font-bold ${
                                    h.score >= 75 ? 'text-green-600' : h.score >= 50 ? 'text-yellow-600' : 'text-red-600'
                                }`}>{h.score}%</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Study Path + Peer Benchmarks */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <StudyPathPlanner userId={USER_ID} subject={coachName || 'General'} />
                <PeerBenchmark benchmarks={benchmarks} />
            </div>
        </div>
    );
}
