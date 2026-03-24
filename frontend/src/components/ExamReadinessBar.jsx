export default function ExamReadinessBar({ score }) {
    const pct = Math.min(100, Math.max(0, score || 0));
    const color = pct >= 75 ? '#22c55e' : pct >= 50 ? '#f59e0b' : '#ef4444';
    const radius = 54;
    const circumference = 2 * Math.PI * radius;
    const dashOffset = circumference - (pct / 100) * circumference;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5 flex flex-col items-center">
            <h3 className="font-bold text-gray-800 mb-4">📊 Exam Readiness</h3>
            <svg width="140" height="140" className="-rotate-90">
                <circle cx="70" cy="70" r={radius} fill="none" stroke="#e5e7eb" strokeWidth="12" />
                <circle
                    cx="70" cy="70" r={radius} fill="none"
                    stroke={color} strokeWidth="12"
                    strokeDasharray={circumference}
                    strokeDashoffset={dashOffset}
                    strokeLinecap="round"
                    style={{ transition: 'stroke-dashoffset 1s ease' }}
                />
            </svg>
            <div className="text-center -mt-20 mb-8">
                <span className="text-4xl font-black" style={{ color }}>{pct}%</span>
                <p className="text-xs text-gray-400 mt-1">Exam Ready</p>
            </div>
            <p className="text-xs text-center text-gray-500">
                {pct >= 75 ? '🟢 Well prepared! Keep it up.' : pct >= 50 ? '🟡 Almost there. Review weak topics.' : '🔴 Focus on weak areas now.'}
            </p>
        </div>
    );
}
