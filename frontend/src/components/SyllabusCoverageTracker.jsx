export default function SyllabusCoverageTracker({ coverage }) {
    if (!coverage) return null;
    const { total_uploaded, total_tested, untested, coverage_pct } = coverage;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">📚 Syllabus Coverage</h3>

            {/* Progress bar */}
            <div className="mb-4">
                <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-600">Topics Tested</span>
                    <span className="font-bold text-blue-600">{coverage_pct}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-3">
                    <div
                        className="bg-gradient-to-r from-blue-500 to-purple-500 h-3 rounded-full transition-all duration-700"
                        style={{ width: `${coverage_pct}%` }}
                    ></div>
                </div>
                <div className="flex justify-between text-xs text-gray-400 mt-1">
                    <span>{total_tested} tested</span>
                    <span>{total_uploaded} total</span>
                </div>
            </div>

            {/* Untested topics */}
            {untested.length > 0 && (
                <div>
                    <p className="text-xs font-semibold text-orange-600 mb-2">⚠️ Untested Topics:</p>
                    <div className="flex flex-wrap gap-2">
                        {untested.map(t => (
                            <span key={t} className="px-2 py-1 bg-orange-50 border border-orange-200 rounded-md text-xs text-orange-700">
                                {t}
                            </span>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
