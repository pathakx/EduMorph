export default function PeerBenchmark({ benchmarks }) {
    if (!benchmarks || benchmarks.length === 0) {
        return <p className="text-gray-400 text-sm">Complete more quizzes to unlock peer comparisons.</p>;
    }

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">👥 Peer Benchmarking</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {benchmarks.map((b, i) => (
                    <div key={i} className="border border-gray-100 rounded-xl p-4 bg-gray-50">
                        <p className="font-semibold text-sm text-gray-700 mb-2">{b.topic}</p>
                        <div className="flex justify-between text-xs text-gray-500 mb-2">
                            <span>You: <strong className="text-gray-800">{b.user_score}%</strong></span>
                            <span>Class avg: <strong>{b.class_avg}%</strong></span>
                        </div>
                        <div className={`text-xs font-semibold px-2 py-1 rounded-full inline-block ${
                            b.percentile >= 70 ? 'bg-green-100 text-green-700'
                            : b.percentile >= 40 ? 'bg-yellow-100 text-yellow-700'
                            : 'bg-red-100 text-red-700'
                        }`}>
                            Top {100 - b.percentile}% of class
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}
