import { useState, useEffect } from 'react';

const RANK_STYLES = ['🥇', '🥈', '🥉'];

export default function Leaderboard({ currentUserId }) {
    const [board, setBoard] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch('/api/gamification/leaderboard')
            .then(r => r.json())
            .then(d => setBoard(d.leaderboard || []))
            .catch(() => {})
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <div className="animate-pulse text-gray-400 text-sm p-4">Loading leaderboard…</div>;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">🏆 Class Leaderboard</h3>
            <div className="space-y-2">
                {board.map((entry, i) => {
                    const isMe = entry.id === currentUserId;
                    return (
                        <div key={entry.id}
                             className={`flex items-center space-x-3 p-3 rounded-xl transition-colors
                               ${isMe ? 'bg-purple-50 border border-purple-200' : 'bg-gray-50'}`}>
                            <span className="text-lg w-8 text-center">
                                {i < 3 ? RANK_STYLES[i] : `#${entry.rank}`}
                            </span>
                            <div className="flex-1">
                                <p className="font-semibold text-sm text-gray-800">
                                    {isMe ? `${entry.name} (You)` : `Student ${i + 1}`}
                                </p>
                                <p className="text-xs text-gray-400">Level {entry.level}</p>
                            </div>
                            <span className="font-bold text-purple-600 text-sm">{entry.xp} XP</span>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
