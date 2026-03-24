import { useState } from 'react';
import { AlertTriangle, ChevronDown, ChevronUp, Zap } from 'lucide-react';
import { useAppContext } from '../context/AppContext';

export default function AlertPanel({ alerts, onGenerateRemedial }) {
    const [expanded, setExpanded] = useState(true);
    const { setActiveAlert } = useAppContext();

    if (!alerts || alerts.length === 0) {
        return (
            <div className="bg-green-50 border border-green-200 rounded-xl p-4 flex items-center space-x-3">
                <span className="text-green-500 text-2xl">✅</span>
                <div>
                    <p className="font-semibold text-green-800">All Clear!</p>
                    <p className="text-sm text-green-600">No struggling topic clusters detected.</p>
                </div>
            </div>
        );
    }

    return (
        <div className="bg-red-50 border border-red-200 rounded-xl overflow-hidden">
            {/* Header */}
            <button
                onClick={() => setExpanded(!expanded)}
                className="w-full flex items-center justify-between px-5 py-3 bg-red-100 hover:bg-red-200 transition-colors"
            >
                <div className="flex items-center space-x-2">
                    <AlertTriangle size={18} className="text-red-600" />
                    <span className="font-bold text-red-800">
                        {alerts.length} AI Alert{alerts.length > 1 ? 's' : ''} — Struggling Clusters Detected
                    </span>
                </div>
                {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>

            {/* Alert Cards */}
            {expanded && (
                <div className="divide-y divide-red-100">
                    {alerts.map((alert, i) => (
                        <div key={i} className="px-5 py-4">
                            <div className="flex items-start justify-between gap-4">
                                <div>
                                    <div className="flex items-center space-x-2 mb-1">
                                        <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-bold ${
                                            alert.severity === 'high'
                                                ? 'bg-red-200 text-red-800'
                                                : 'bg-yellow-200 text-yellow-800'
                                        }`}>
                                            {alert.severity === 'high' ? '🔴 HIGH' : '🟡 MEDIUM'}
                                        </span>
                                        <span className="font-semibold text-gray-800">{alert.topic}</span>
                                    </div>
                                    <p className="text-sm text-gray-600">{alert.message}</p>
                                    <p className="text-xs text-gray-400 mt-1">
                                        {alert.failing_count} of {alert.total_students} students below 60%
                                    </p>
                                </div>

                                {/* Glowing CTA Button */}
                                <button
                                    onClick={() => {
                                        setActiveAlert(alert);
                                        onGenerateRemedial(alert);
                                    }}
                                    className="flex-shrink-0 flex items-center space-x-1 px-4 py-2 rounded-lg text-sm font-bold text-white
                                               bg-gradient-to-r from-purple-600 to-red-500
                                               shadow-lg shadow-purple-300
                                               animate-pulse hover:animate-none hover:shadow-xl
                                               transition-all duration-200"
                                >
                                    <Zap size={14} />
                                    <span>Generate Remedial</span>
                                </button>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
