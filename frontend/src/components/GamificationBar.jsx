import { useEffect, useState } from 'react';

const BADGE_META = {
    first_quiz:    { emoji: '🎯', label: 'First Quiz!' },
    perfect_score: { emoji: '💯', label: 'Perfect Score' },
    streak_7:      { emoji: '🔥', label: '7-Day Streak' },
    streak_30:     { emoji: '⚡', label: '30-Day Streak' },
    xp_1000:       { emoji: '🏆', label: '1000 XP' },
};

export default function GamificationBar({ userId }) {
    const [xpData, setXpData] = useState(null);
    const [badges, setBadges] = useState([]);

    useEffect(() => {
        if (!userId) return;
        Promise.all([
            fetch(`/api/gamification/xp/${userId}`).then(r => r.json()),
            fetch(`/api/gamification/badges/${userId}`).then(r => r.json()),
        ]).then(([xp, b]) => {
            setXpData(xp);
            setBadges(b.badges || []);
        }).catch(() => {});
    }, [userId]);

    if (!xpData) return null;

    return (
        <div className="flex items-center space-x-3 px-4 py-2 bg-gradient-to-r from-purple-50 to-blue-50 border-b border-purple-100">
            {/* Level badge */}
            <div className="flex items-center space-x-1.5 bg-purple-600 text-white px-2.5 py-1 rounded-full text-xs font-bold">
                <span>Lv.{xpData.level}</span>
            </div>

            {/* XP bar */}
            <div className="flex-1 max-w-[200px]">
                <div className="flex justify-between text-xs text-purple-700 mb-0.5">
                    <span>{xpData.xp} XP</span>
                    <span>→ {xpData.next_level_xp} XP</span>
                </div>
                <div className="w-full bg-purple-100 rounded-full h-2">
                    <div className="bg-gradient-to-r from-purple-500 to-blue-500 h-2 rounded-full transition-all duration-700"
                         style={{ width: `${xpData.level_progress_pct}%` }} />
                </div>
            </div>

            {/* Streak */}
            {xpData.streak_days > 0 && (
                <div className="flex items-center space-x-1 text-orange-600 text-xs font-bold">
                    <span>🔥</span><span>{xpData.streak_days}d</span>
                </div>
            )}

            {/* Recent badges */}
            <div className="flex space-x-1">
                {badges.slice(-3).map((b, i) => (
                    <span key={i} title={BADGE_META[b.badge_type]?.label || b.badge_type}
                          className="text-base cursor-help">
                        {BADGE_META[b.badge_type]?.emoji || '🏅'}
                    </span>
                ))}
            </div>
        </div>
    );
}
