const STATUS_STYLES = {
    active:     'bg-green-100 text-green-700',
    struggling: 'bg-yellow-100 text-yellow-700',
    inactive:   'bg-red-100 text-red-700',
};

export default function EngagementTable({ engagement }) {
    if (!engagement || engagement.length === 0) return null;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">📈 Student Engagement</h3>
            <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                    <thead>
                        <tr className="border-b border-gray-100">
                            {['Student','Chat Qs','Flashcards','Quizzes','Status'].map(h => (
                                <th key={h} className="text-left px-3 py-2 text-xs font-semibold text-gray-500">{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {engagement.map((row, i) => (
                            <tr key={i} className="border-b border-gray-50 hover:bg-gray-50">
                                <td className="px-3 py-2 font-medium text-gray-800">{row.student_name}</td>
                                <td className="px-3 py-2 text-center text-gray-600">{row.chat_questions}</td>
                                <td className="px-3 py-2 text-center text-gray-600">{row.flashcards_viewed}</td>
                                <td className="px-3 py-2 text-center text-gray-600">{row.quizzes_taken}</td>
                                <td className="px-3 py-2">
                                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${STATUS_STYLES[row.activity_status]}`}>
                                        {row.activity_status}
                                    </span>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}
