import { useState } from 'react';

function FlashCard3D({ card }) {
    const [flipped, setFlipped] = useState(false);

    return (
        <div
            className="cursor-pointer"
            style={{ perspective: '1000px', height: '260px' }}
            onClick={() => setFlipped(f => !f)}
        >
            <div
                style={{
                    position: 'relative', width: '100%', height: '100%',
                    transformStyle: 'preserve-3d',
                    transition: 'transform 0.6s cubic-bezier(0.23, 1, 0.32, 1)',
                    transform: flipped ? 'rotateY(180deg)' : 'rotateY(0deg)',
                }}
            >
                {/* FRONT */}
                <div style={{ backfaceVisibility: 'hidden', position: 'absolute', inset: 0 }}
                     className="bg-gradient-to-br from-blue-600 to-purple-700 rounded-2xl p-5 flex flex-col justify-between shadow-lg">
                    <span className="text-xs font-bold text-blue-200 uppercase tracking-widest">Concept</span>
                    <div>
                        <h3 className="text-white font-black text-xl mb-2">{card.concept}</h3>
                        <p className="text-blue-100 text-sm line-clamp-3">{card.definition}</p>
                    </div>
                    <span className="text-blue-300 text-xs">Click to flip →</span>
                </div>

                {/* BACK */}
                <div style={{ backfaceVisibility: 'hidden', position: 'absolute', inset: 0, transform: 'rotateY(180deg)' }}
                     className="bg-white rounded-2xl p-5 flex flex-col justify-between shadow-lg border border-purple-100 overflow-y-auto">
                    <div className="space-y-3">
                        {card.deep_explanation && (
                            <div>
                                <p className="text-xs font-bold text-purple-600 uppercase mb-1">Deep Dive</p>
                                <p className="text-sm text-gray-700 line-clamp-4">{card.deep_explanation}</p>
                            </div>
                        )}
                        {card.real_life_examples && (
                            <div>
                                <p className="text-xs font-bold text-green-600 uppercase mb-1">Real-Life Example</p>
                                <p className="text-sm text-gray-600 italic">{card.real_life_examples}</p>
                            </div>
                        )}
                        {card.exam_tips && (
                            <div>
                                <p className="text-xs font-bold text-orange-500 uppercase mb-1">Exam Tip</p>
                                <p className="text-sm text-gray-600">{card.exam_tips}</p>
                            </div>
                        )}
                        {card.mnemonics && (
                            <div>
                                <p className="text-xs font-bold text-pink-500 uppercase mb-1">Mnemonic</p>
                                <p className="text-sm text-gray-600">🧠 {card.mnemonics}</p>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}

export default function FlashcardGrid3D({ flashcards, onDownload }) {
    if (!flashcards?.length) return null;

    return (
        <div>
            <div className="flex justify-between items-center mb-4">
                <p className="text-sm text-gray-500">{flashcards.length} cards — click any card to flip</p>
                {onDownload && (
                    <button onClick={onDownload}
                        className="px-4 py-2 text-sm font-semibold border border-purple-300 text-purple-700 rounded-lg hover:bg-purple-50 transition-colors">
                        ⬇ Download .md
                    </button>
                )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                {flashcards.map((card, i) => <FlashCard3D key={i} card={card} />)}
            </div>
        </div>
    );
}
