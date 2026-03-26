import { useState, useEffect } from 'react';

const BADGE_META = {
    first_quiz:    { emoji: '🎯', label: 'First Quiz!', desc: 'Complete your first quiz' },
    perfect_score: { emoji: '💯', label: 'Perfect Score', desc: 'Score 100% on any quiz' },
    streak_7:      { emoji: '🔥', label: '7-Day Streak', desc: 'Study for 7 consecutive days' },
    streak_30:     { emoji: '⚡', label: '30-Day Streak', desc: 'Study for 30 consecutive days' },
    xp_1000:       { emoji: '🏆', label: '1000 XP', desc: 'Earn a total of 1000 XP' },
};

export default function BadgeGallery({ userId }) {
    const [earnedBadges, setEarnedBadges] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        if (!userId) return;
        fetch(`/api/gamification/badges/${userId}`)
            .then(r => r.json())
            .then(data => setEarnedBadges(data.badges.map(b => b.badge_type)))
            .catch(() => {})
            .finally(() => setLoading(false));
    }, [userId]);

    if (loading) return null;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5 mt-4">
            <h3 className="font-bold text-gray-800 mb-4">🎖️ Achievement Badges</h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                {Object.entries(BADGE_META).map(([type, meta]) => {
                    const earned = earnedBadges.includes(type);
                    return (
                        <div key={type} className={`p-4 rounded-xl border flex flex-col items-center text-center transition-all ${
                            earned 
                                ? 'bg-gradient-to-b from-purple-50 to-white border-purple-200 shadow-sm' 
                                : 'bg-gray-50 border-gray-200 opacity-60 grayscale'
                        }`}>
                            <div className="text-4xl mb-2">{meta.emoji}</div>
                            <div className="font-semibold text-sm text-gray-800">{meta.label}</div>
                            <div className="text-xs text-gray-500 mt-1">{meta.desc}</div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
