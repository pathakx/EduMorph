import { Bot, User, FileText } from 'lucide-react';

function CitationText({ text, sources, onCitationClick }) {
    if (!text) return null;
    
    // Split by [Doc N...] or similar citations
    const parts = text.split(/(\[Doc\s*\d+(?:,\s*Pg\s*\d+)?\])/gi);
    
    return (
        <span className="whitespace-pre-wrap">
            {parts.map((part, i) => {
                const match = part.match(/\[Doc\s*(\d+)(?:,\s*Pg\s*(\d+))?\]/i);
                if (match && sources) {
                    const docIdx = parseInt(match[1]) - 1;
                    const page = match[2] ? parseInt(match[2]) : 1;
                    const source = sources[docIdx];
                    
                    return (
                        <button key={i}
                            onClick={() => source && onCitationClick && onCitationClick(source, page)}
                            className="inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded bg-blue-100 text-blue-700 text-xs font-semibold hover:bg-blue-200 transition-colors"
                            title={source ? source.document_name : 'Unknown source'}
                        >
                            {part}
                        </button>
                    );
                }
                
                // Simple bold parsing
                const boldParts = part.split(/(\*\*.*?\*\*)/g);
                return (
                    <span key={i}>
                        {boldParts.map((bp, j) => {
                            if (bp.startsWith('**') && bp.endsWith('**')) {
                                return <strong key={j}>{bp.slice(2, -2)}</strong>;
                            }
                            return <span key={j}>{bp}</span>;
                        })}
                    </span>
                );
            })}
        </span>
    );
}

export default function MessageBubble({ message, onCitationClick }) {
    const isUser = message.role === 'user';

    return (
        <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
            <div className={`flex items-start space-x-2 max-w-xs lg:max-w-md ${isUser ? 'flex-row-reverse space-x-reverse' : ''}`}>
                <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                    isUser 
                        ? 'bg-gradient-to-r from-green-400 to-blue-500' 
                        : 'bg-gradient-to-r from-purple-400 to-pink-500'
                }`}>
                    {isUser ? (
                        <User className="w-4 h-4 text-white" />
                    ) : (
                        <Bot className="w-4 h-4 text-white" />
                    )}
                </div>
                <div className={`px-4 py-2 rounded-lg ${
                    isUser 
                        ? 'bg-blue-500 text-white' 
                        : message.isError
                        ? 'bg-red-50 text-red-700 border border-red-200'
                        : 'bg-white text-gray-800 border border-gray-200 shadow-sm'
                }`}>
                    <div className="text-sm leading-relaxed">
                        <CitationText 
                            text={message.content} 
                            sources={message.sources} 
                            onCitationClick={onCitationClick} 
                        />
                    </div>

                    {/* Sources */}
                    {message.sources && message.sources.length > 0 && (
                        <div className="mt-2 pt-2 border-t border-gray-200 flex flex-wrap gap-1">
                            <span className="text-xs text-gray-500 flex items-center space-x-1">
                                <FileText size={10} />
                                <span>Sources:</span>
                            </span>
                            {message.sources.map((source, i) => (
                                <span key={i} className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">
                                    {source.document_name}
                                </span>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
