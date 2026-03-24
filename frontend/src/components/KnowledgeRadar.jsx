import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Tooltip } from 'recharts';

export default function KnowledgeRadar({ mastery }) {
    if (!mastery || mastery.length === 0) {
        return (
            <div className="flex items-center justify-center h-48 text-gray-400 text-sm">
                Take quizzes to see your Knowledge Radar grow 🎯
            </div>
        );
    }

    const data = mastery.map(m => ({
        topic: m.topic.length > 12 ? m.topic.slice(0, 12) + '…' : m.topic,
        score: Math.round(m.mastery_score),
        fullMark: 100
    }));

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-1">🕸️ Knowledge Radar</h3>
            <p className="text-xs text-gray-400 mb-4">Your topic mastery from quiz history</p>
            <ResponsiveContainer width="100%" height={280}>
                <RadarChart data={data} margin={{ top: 10, right: 30, bottom: 10, left: 30 }}>
                    <PolarGrid stroke="#e5e7eb" />
                    <PolarAngleAxis dataKey="topic" tick={{ fontSize: 11, fill: '#6b7280' }} />
                    <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fontSize: 10 }} />
                    <Radar
                        name="Mastery"
                        dataKey="score"
                        stroke="#7c3aed"
                        fill="#7c3aed"
                        fillOpacity={0.25}
                        strokeWidth={2}
                    />
                    <Tooltip formatter={(v) => [`${v}%`, 'Mastery']} />
                </RadarChart>
            </ResponsiveContainer>
        </div>
    );
}
