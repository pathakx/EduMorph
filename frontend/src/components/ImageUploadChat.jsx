import { useState, useRef, useEffect } from 'react';
import { Send, Image as ImageIcon, Loader, X } from 'lucide-react';

export default function ImageUploadChat({ userId }) {
    const [messages, setMessages] = useState([{
        id: 'welcome',
        role: 'assistant',
        content: 'Hi! I am your Multimodal AI Coach. Upload an image, diagram, or textbook page and ask me a question about it!'
    }]);
    const [input, setInput] = useState('');
    const [selectedImage, setSelectedImage] = useState(null);
    const [imagePreview, setImagePreview] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    
    const messagesEndRef = useRef(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    const handleImageChange = (e) => {
        const file = e.target.files?.[0];
        if (file) {
            setSelectedImage(file);
            const reader = new FileReader();
            reader.onloadend = () => setImagePreview(reader.result);
            reader.readAsDataURL(file);
        }
    };

    const clearImage = () => {
        setSelectedImage(null);
        setImagePreview(null);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!input.trim() || !selectedImage || isLoading) return;

        const userMessage = input.trim();
        const userMsgId = Date.now();
        
        setMessages(prev => [...prev, {
            id: userMsgId,
            role: 'user',
            content: userMessage,
            image: imagePreview
        }]);
        
        setInput('');
        setIsLoading(true);

        const formData = new FormData();
        formData.append('question', userMessage);
        formData.append('file', selectedImage);
        if (userId) formData.append('user_id', userId);

        try {
            const response = await fetch('/api/multimodal/ask-image', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            
            if (!response.ok) throw new Error(data.detail || 'Failed to process image');

            setMessages(prev => [...prev, {
                id: Date.now() + 1,
                role: 'assistant',
                content: data.answer
            }]);
            
            // Clear image after successful send so they can send followups or new images
            clearImage();
        } catch (error) {
            setMessages(prev => [...prev, {
                id: Date.now() + 1,
                role: 'assistant',
                content: `❌ Sorry, I encountered an error: ${error.message}. Please try again.`,
                isError: true
            }]);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="flex flex-col h-[calc(100vh-140px)] bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden relative">
            <div className="bg-gradient-to-r from-blue-500 to-indigo-600 text-white p-4">
                <h2 className="font-semibold text-lg flex items-center space-x-2">
                    <ImageIcon size={20} />
                    <span>Multimodal Image Q&A</span>
                </h2>
                <p className="text-sm text-blue-100 italic opacity-90">Powered by Llama-4 Vision</p>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-gray-50">
                {messages.map((msg) => (
                    <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                        <div className={`max-w-[80%] rounded-xl p-4 ${
                            msg.role === 'user' ? 'bg-blue-600 text-white' : 
                            msg.isError ? 'bg-red-50 text-red-600 border border-red-200' : 'bg-white border border-gray-200 text-gray-800'
                        }`}>
                            {msg.image && (
                                <img src={msg.image} alt="Upload" className="max-w-xs rounded-lg mb-2 border border-blue-400" />
                            )}
                            <div className="prose prose-sm whitespace-pre-wrap">{msg.content}</div>
                        </div>
                    </div>
                ))}
                
                {isLoading && (
                    <div className="flex items-center space-x-2 text-gray-500 p-4">
                        <Loader className="animate-spin" size={20} />
                        <span>Analyzing image...</span>
                    </div>
                )}
                <div ref={messagesEndRef} />
            </div>

            {imagePreview && (
                <div className="p-3 bg-gray-100 border-t border-gray-200 flex items-start">
                    <div className="relative inline-block">
                        <img src={imagePreview} alt="Preview" className="h-20 w-auto rounded-md border border-gray-300 shadow-sm" />
                        <button 
                            type="button" 
                            onClick={clearImage}
                            className="absolute -top-2 -right-2 bg-red-500 text-white p-1 rounded-full hover:bg-red-600 shadow"
                        >
                            <X size={14} />
                        </button>
                    </div>
                </div>
            )}

            <form onSubmit={handleSubmit} className="p-4 bg-white border-t border-gray-200">
                <div className="flex space-x-2">
                    <label className="flex items-center justify-center p-3 text-gray-500 hover:text-blue-600 hover:bg-blue-50 rounded-lg cursor-pointer transition-colors border border-gray-200">
                        <input type="file" accept="image/*" className="hidden" onChange={handleImageChange} />
                        <ImageIcon size={20} />
                    </label>
                    
                    <input
                        type="text"
                        className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none"
                        placeholder="Ask about your image..."
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        disabled={isLoading}
                    />
                    
                    <button
                        type="submit"
                        className="px-6 py-3 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition disabled:opacity-50"
                        disabled={!input.trim() || !selectedImage || isLoading}
                    >
                        <Send size={18} />
                    </button>
                </div>
            </form>
        </div>
    );
}
