import { useState, useEffect } from 'react';

const METRIC_COLORS = {
    '✅ On target': 'text-green-600 bg-green-50 border-green-200',
    '⚠️ Above target': 'text-red-600 bg-red-50 border-red-200',
    '⚠️ Below target': 'text-yellow-600 bg-yellow-50 border-yellow-200',
};

export default function KPIDashboard() {
    const [kpi, setKpi] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch('/api/intelligence/kpi')
            .then(r => r.json())
            .then(setKpi)
            .catch(console.error)
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <div className="animate-pulse text-gray-400 text-sm">Loading KPI…</div>;
    if (!kpi) return null;

    const metrics = [
        {
            label: 'Avg Response Latency',
            value: `${kpi.latency.avg_ms} ms`,
            target: `Target: < ${kpi.latency.target_ms} ms`,
            sub: `P95: ${kpi.latency.p95_ms} ms`,
            status: kpi.latency.status,
        },
        {
            label: 'Cache Hit Rate (M₁)',
            value: `${kpi.cache.hit_rate_pct}%`,
            target: `Target: ≥ ${kpi.cache.target_pct}%`,
            sub: `${kpi.cache.total_queries} queries`,
            status: kpi.cache.status,
        },
        {
            label: 'Hallucination Flag Rate',
            value: `${kpi.hallucination.flagged_rate_pct}%`,
            target: `Target: ≤ ${kpi.hallucination.target_pct}%`,
            sub: `${kpi.hallucination.total_responses} responses`,
            status: kpi.hallucination.status,
        },
    ];

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">📐 System KPIs (Research Paper Benchmarks)</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {metrics.map((m, i) => (
                    <div key={i} className={`rounded-xl border p-4 ${METRIC_COLORS[m.status] || ''}`}>
                        <p className="text-xs font-semibold opacity-70 mb-1">{m.label}</p>
                        <p className="text-2xl font-black mb-0.5">{m.value}</p>
                        <p className="text-xs opacity-60">{m.target}</p>
                        <p className="text-xs opacity-50 mt-1">{m.sub}</p>
                        <p className="text-xs font-bold mt-2">{m.status}</p>
                    </div>
                ))}
            </div>
        </div>
    );
}
