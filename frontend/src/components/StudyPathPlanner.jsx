import { useState } from 'react';
import { generateStudyPath } from '../api/ragApi';

const COLORS = ['bg-blue-100 text-blue-800', 'bg-purple-100 text-purple-800',
                 'bg-green-100 text-green-800', 'bg-yellow-100 text-yellow-800',
                 'bg-red-100 text-red-800'];

export default function StudyPathPlanner({ userId, subject }) {
    const [examDate, setExamDate] = useState('');
    const [plan, setPlan] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const handleGenerate = async () => {
        if (!examDate) return;
        setLoading(true); setError('');
        try {
            const data = await generateStudyPath(userId, examDate, subject);
            setPlan(data.study_plan || []);
        } catch (e) {
            setError('Failed to generate study path. Try again.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-1">📅 AI Study Path</h3>
            <p className="text-xs text-gray-400 mb-4">Enter your exam date to get a personalised day-by-day plan</p>

            <div className="flex space-x-3 mb-5">
                <input
                    type="date"
                    value={examDate}
                    min={new Date().toISOString().split('T')[0]}
                    onChange={e => setExamDate(e.target.value)}
                    className="flex-1 border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-purple-400 outline-none"
                />
                <button
                    onClick={handleGenerate}
                    disabled={!examDate || loading}
                    className="px-4 py-2 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-lg text-sm font-semibold hover:opacity-90 disabled:opacity-50 transition-opacity"
                >
                    {loading ? 'Generating…' : '⚡ Generate Plan'}
                </button>
            </div>

            {error && <p className="text-red-500 text-sm mb-3">{error}</p>}

            {plan.length > 0 && (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                    {plan.map((item, i) => (
                        <div key={i} className={`flex items-start space-x-3 p-3 rounded-lg ${COLORS[i % COLORS.length]}`}>
                            <div className="text-xs font-bold whitespace-nowrap mt-0.5">Day {item.day}</div>
                            <div className="flex-1">
                                <p className="font-semibold text-sm">{item.topic}</p>
                                <p className="text-xs opacity-80">{item.task}</p>
                            </div>
                            <div className="text-xs whitespace-nowrap opacity-70">{item.duration_min} min</div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
