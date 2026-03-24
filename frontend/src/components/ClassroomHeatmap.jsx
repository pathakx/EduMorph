import { useMemo } from 'react';

const STATUS_COLORS = {
    green:    'bg-green-500 text-white',
    yellow:   'bg-yellow-400 text-gray-900',
    red:      'bg-red-500 text-white',
    untested: 'bg-gray-100 text-gray-400',
};

const STATUS_LABELS = {
    green:    '≥75%',
    yellow:   '50–74%',
    red:      '<50%',
    untested: 'N/A',
};

export default function ClassroomHeatmap({ rows, topics, studentCount }) {
    // Build a map: student_name -> { topic -> row }
    const grid = useMemo(() => {
        const map = {};
        rows.forEach(row => {
            if (!map[row.student_name]) map[row.student_name] = {};
            map[row.student_name][row.topic] = row;
        });
        return map;
    }, [rows]);

    const studentNames = Object.keys(grid);

    return (
        <div className="overflow-x-auto rounded-xl border border-gray-200">
            <table className="min-w-full border-collapse text-sm">
                <thead>
                    <tr className="bg-gray-50">
                        <th className="sticky left-0 bg-gray-50 px-4 py-3 text-left font-semibold text-gray-700 border-b border-r border-gray-200 min-w-[140px]">
                            Student
                        </th>
                        {topics.map(topic => (
                            <th key={topic} className="px-3 py-3 text-center font-semibold text-gray-700 border-b border-gray-200 min-w-[110px] whitespace-nowrap">
                                {topic}
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {studentNames.map((name, rowIdx) => (
                        <tr key={name} className={rowIdx % 2 === 0 ? 'bg-white' : 'bg-gray-50/50'}>
                            <td className="sticky left-0 px-4 py-2.5 font-medium text-gray-800 border-r border-gray-200 bg-inherit whitespace-nowrap">
                                {name}
                            </td>
                            {topics.map(topic => {
                                const cell = grid[name]?.[topic];
                                const status = cell?.status || 'untested';
                                return (
                                    <td key={topic} className="px-3 py-2 text-center">
                                        <span className={`inline-block px-2.5 py-1 rounded-lg text-xs font-semibold ${STATUS_COLORS[status]}`}>
                                            {cell?.score != null ? `${cell.score}%` : STATUS_LABELS[status]}
                                        </span>
                                    </td>
                                );
                            })}
                        </tr>
                    ))}
                </tbody>
            </table>

            {/* Legend */}
            <div className="flex items-center space-x-4 px-4 py-3 bg-gray-50 border-t border-gray-200 text-xs text-gray-600">
                <span className="font-semibold">Legend:</span>
                {Object.entries(STATUS_COLORS).map(([status, cls]) => (
                    <span key={status} className="flex items-center space-x-1">
                        <span className={`inline-block w-5 h-4 rounded ${cls}`}></span>
                        <span>{STATUS_LABELS[status]}</span>
                    </span>
                ))}
            </div>
        </div>
    );
}
