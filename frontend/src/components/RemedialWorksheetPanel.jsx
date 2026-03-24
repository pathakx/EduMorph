import { useState } from 'react';
import { X, Download, Send } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { generateRemedialWorksheet, shareWorksheet } from '../api/ragApi';

export default function RemedialWorksheetPanel({ alert, students, onClose }) {
    const [worksheet, setWorksheet] = useState('');
    const [loading, setLoading] = useState(false);
    const [sharing, setSharing] = useState(false);
    const [shared, setShared] = useState(false);
    const [error, setError] = useState('');

    const handleGenerate = async () => {
        setLoading(true);
        setError('');
        try {
            const data = await generateRemedialWorksheet(
                alert.topic,
                alert.failing_concepts || []
            );
            setWorksheet(data.worksheet_markdown);
        } catch (e) {
            setError('Failed to generate worksheet. Check your GROQ_API_KEY and try again.');
        } finally {
            setLoading(false);
        }
    };

    const handleDownload = () => {
        const blob = new Blob([worksheet], { type: 'text/markdown' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `remedial_${alert.topic.replace(/\s+/g, '_')}.md`;
        a.click();
        URL.revokeObjectURL(url);
    };

    const handleDeployToStudents = async () => {
        setSharing(true);
        try {
            const studentIds = students.map(s => s.id);
            await shareWorksheet(worksheet, alert.topic, studentIds);
            setShared(true);
        } catch (e) {
            setError('Failed to deploy. Try again.');
        } finally {
            setSharing(false);
        }
    };

    return (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] flex flex-col">
                {/* Header */}
                <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
                    <div>
                        <h2 className="font-bold text-gray-900 text-lg">Remedial Worksheet</h2>
                        <p className="text-sm text-gray-500">Topic: <span className="font-semibold text-purple-600">{alert.topic}</span></p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg">
                        <X size={20} />
                    </button>
                </div>

                {/* Body */}
                <div className="flex-1 overflow-y-auto px-6 py-4">
                    {!worksheet && !loading && (
                        <div className="text-center py-12">
                            <p className="text-gray-500 mb-6">
                                Generate a targeted remedial worksheet for students who failed <strong>{alert.topic}</strong>.
                                <br />
                                <span className="text-xs text-gray-400">Uses uploaded curriculum documents as context.</span>
                            </p>
                            <button
                                onClick={handleGenerate}
                                className="px-8 py-3 bg-gradient-to-r from-purple-600 to-red-500 text-white rounded-xl font-bold
                                           shadow-lg shadow-purple-200 hover:shadow-purple-300 hover:scale-105
                                           transition-all duration-200 animate-pulse hover:animate-none"
                            >
                                ⚡ Generate Remedial Worksheet
                            </button>
                        </div>
                    )}

                    {loading && (
                        <div className="flex flex-col items-center justify-center py-16">
                            <div className="w-12 h-12 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mb-4"></div>
                            <p className="text-gray-500 text-sm animate-pulse">AI is generating your worksheet...</p>
                        </div>
                    )}

                    {worksheet && (
                        <div className="prose prose-sm max-w-none">
                            <ReactMarkdown>{worksheet}</ReactMarkdown>
                        </div>
                    )}

                    {error && (
                        <p className="text-red-600 text-sm bg-red-50 rounded-lg p-3 mt-4">{error}</p>
                    )}
                </div>

                {/* Footer actions */}
                {worksheet && (
                    <div className="flex items-center justify-end space-x-3 px-6 py-4 border-t border-gray-200 bg-gray-50 rounded-b-2xl">
                        <button
                            onClick={handleDownload}
                            className="flex items-center space-x-2 px-4 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-100 transition-colors"
                        >
                            <Download size={16} />
                            <span>Download .md</span>
                        </button>
                        <button
                            onClick={handleDeployToStudents}
                            disabled={sharing || shared}
                            className={`flex items-center space-x-2 px-5 py-2 rounded-lg text-sm font-bold text-white transition-all ${
                                shared
                                    ? 'bg-green-500 cursor-default'
                                    : 'bg-gradient-to-r from-blue-600 to-purple-600 hover:scale-105 shadow-md'
                            }`}
                        >
                            <Send size={16} />
                            <span>{shared ? '✓ Deployed to Students' : sharing ? 'Deploying...' : 'Deploy to All Students'}</span>
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}
