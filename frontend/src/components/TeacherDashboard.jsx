import { useState, useEffect } from 'react';
import { Users, BookOpen, BarChart2, RefreshCw } from 'lucide-react';
import AlertPanel from './AlertPanel';
import ClassroomHeatmap from './ClassroomHeatmap';
import SyllabusCoverageTracker from './SyllabusCoverageTracker';
import RemedialWorksheetPanel from './RemedialWorksheetPanel';
import EngagementTable from './EngagementTable';
import { getEngagementSummary, runDiagnostic, getSyllabusCoverage, getStudents } from '../api/ragApi';

const KNOWN_TOPICS = ["Newton's Laws", "Kinetic Friction", "Thermodynamics", "Waves", "Optics"];

export default function TeacherDashboard({ coaches, documents }) {
    const [heatmapData, setHeatmapData]     = useState(null);
    const [alerts, setAlerts]               = useState([]);
    const [coverage, setCoverage]           = useState(null);
    const [students, setStudents]           = useState([]);
    const [engagement, setEngagement]       = useState([]);
    const [loading, setLoading]             = useState(true);
    const [activeAlert, setActiveAlert]     = useState(null); // for remedial panel
    const [error, setError]                 = useState('');

    const loadData = async () => {
        setLoading(true);
        setError('');
        try {
            const [heatmap, alertsData, engagementData, coverageData, studentsData] = await Promise.all([
                fetch('/api/analytics/heatmap').then(r => r.json()),
                runDiagnostic(),   // runs AI diagnostic and returns fresh alerts
                getEngagementSummary(),
                getSyllabusCoverage(KNOWN_TOPICS, ["Newton's Laws", "Kinetic Friction"]),
                getStudents(),
            ]);
            
            setHeatmapData({ 
                rows: heatmap.rows, 
                topics: [...new Set(heatmap.rows.map(r => r.topic))], 
                student_count: [...new Set(heatmap.rows.map(r => r.student_id))].length 
            });
            setAlerts(alertsData.alerts || []);
            setEngagement(engagementData.engagement || []);
            setCoverage(coverageData);
            setStudents(studentsData.students || []);
        } catch (e) {
            setError('Failed to load teacher data. Ensure the backend is running.');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { loadData(); }, []);

    if (loading) {
        return (
            <div className="flex flex-col items-center justify-center h-64">
                <div className="w-10 h-10 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mb-4"></div>
                <p className="text-gray-500 animate-pulse">Loading classroom intelligence...</p>
            </div>
        );
    }

    return (
        <div className="space-y-6 pb-10">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold bg-gradient-to-r from-purple-600 to-red-500 bg-clip-text text-transparent">
                        🏫 Teacher Dashboard
                    </h1>
                    <p className="text-sm text-gray-500 mt-0.5">Classroom Intelligence Engine — EduMorph+</p>
                </div>
                <button
                    onClick={loadData}
                    className="flex items-center space-x-2 px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50 transition-colors"
                >
                    <RefreshCw size={14} />
                    <span>Refresh</span>
                </button>
            </div>

            {error && (
                <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-red-700 text-sm">{error}</div>
            )}

            {/* Stats Row */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                    { icon: <Users size={20} />, label: 'Students', value: heatmapData?.student_count || 0, color: 'text-blue-600' },
                    { icon: <BookOpen size={20} />, label: 'Topics', value: heatmapData?.topics?.length || 0, color: 'text-purple-600' },
                    { icon: <BarChart2 size={20} />, label: 'Active Alerts', value: alerts.length, color: 'text-red-600' },
                    { icon: <span className="text-lg">📄</span>, label: 'Documents', value: documents.length, color: 'text-green-600' },
                ].map(({ icon, label, value, color }) => (
                    <div key={label} className="bg-white rounded-xl border border-gray-200 p-4 flex items-center space-x-3">
                        <div className={`${color}`}>{icon}</div>
                        <div>
                            <p className="text-2xl font-bold text-gray-800">{value}</p>
                            <p className="text-xs text-gray-500">{label}</p>
                        </div>
                    </div>
                ))}
            </div>

            {/* Alerts */}
            <section>
                <h2 className="font-bold text-gray-700 mb-3">🔔 AI Alerts — Struggling Clusters</h2>
                <AlertPanel
                    alerts={alerts}
                    onGenerateRemedial={(alert) => setActiveAlert(alert)}
                />
            </section>

            {/* Engagement Summary Integration */}
            <section>
                <EngagementTable engagement={engagement} />
            </section>

            {/* Coverage + Heatmap grid */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-1">
                    <SyllabusCoverageTracker coverage={coverage} />
                </div>
                <div className="lg:col-span-2 bg-white rounded-xl border border-gray-200 p-5">
                    <h3 className="font-bold text-gray-800 mb-4">🗺️ Classroom Mastery Heatmap</h3>
                    {heatmapData ? (
                        <ClassroomHeatmap
                            rows={heatmapData.rows}
                            topics={heatmapData.topics}
                            studentCount={heatmapData.student_count}
                        />
                    ) : (
                        <p className="text-gray-400 text-sm">No data available.</p>
                    )}
                </div>
            </div>

            {/* Remedial Panel Modal */}
            {activeAlert && (
                <RemedialWorksheetPanel
                    alert={activeAlert}
                    students={students}
                    onClose={() => setActiveAlert(null)}
                />
            )}
        </div>
    );
}
