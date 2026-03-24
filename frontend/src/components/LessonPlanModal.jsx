import { useState } from 'react';
import { X, Download } from 'lucide-react';
import ReactMarkdown from 'react-markdown';

export default function LessonPlanModal({ topic, clusterInfo, onClose }) {
    const [plan, setPlan] = useState('');
    const [loading, setLoading] = useState(false);

    const generate = async () => {
        setLoading(true);
        try {
            const res = await fetch('/api/intelligence/lesson-plan', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ topic }),
            });
            const data = await res.json();
            setPlan(data.lesson_plan_markdown || '');
        } catch (e) {
            setPlan('Error generating plan. Please try again.');
        } finally {
            setLoading(false);
        }
    };

    const download = () => {
        const blob = new Blob([plan], { type: 'text/markdown' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `lesson_plan_${topic.replace(/\s+/g,'_')}.md`;
        a.click();
    };

    return (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[88vh] flex flex-col">
                <div className="flex items-center justify-between px-6 py-4 border-b">
                    <div>
                        <h2 className="font-bold text-gray-900">📋 Lesson Plan</h2>
                        <p className="text-sm text-gray-500">
                            Topic: <span className="font-semibold text-purple-600">{topic}</span>
                            {clusterInfo && ` · ${clusterInfo.struggling_count} struggling students`}
                        </p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg"><X size={18} /></button>
                </div>

                <div className="flex-1 overflow-y-auto px-6 py-4">
                    {!plan && !loading && (
                        <div className="text-center py-10">
                            <p className="text-gray-400 mb-6 text-sm">AI will generate a 45-minute lesson plan for the struggling cluster.</p>
                            <button onClick={generate}
                                className="px-6 py-3 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-xl font-bold hover:opacity-90">
                                Generate Lesson Plan
                            </button>
                        </div>
                    )}
                    {loading && (
                        <div className="flex flex-col items-center py-12">
                            <div className="w-10 h-10 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mb-3" />
                            <p className="text-gray-400 text-sm animate-pulse">Designing lesson plan…</p>
                        </div>
                    )}
                    {plan && <div className="prose prose-sm max-w-none"><ReactMarkdown>{plan}</ReactMarkdown></div>}
                </div>

                {plan && (
                    <div className="flex justify-end px-6 py-4 border-t bg-gray-50 rounded-b-2xl">
                        <button onClick={download}
                            className="flex items-center space-x-2 px-4 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-100">
                            <Download size={15} /> <span>Download .md</span>
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}
