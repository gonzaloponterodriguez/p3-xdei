import { useState, useCallback, useEffect, useRef } from 'react';
import { MessageCircle, X, Send, AlertCircle, Loader } from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function ChatWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      content: '¡Hola! Soy tu asistente de IA de SmartTourism. Puedo ayudarte con recomendaciones de eventos, información sobre POIs y mucho más. ¿En qué puedo ayudarte?',
      timestamp: new Date()
    }
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const messagesEndRef = useRef(null);

  // Auto-scroll to latest message
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const handleSendMessage = useCallback(async () => {
    const trimmedInput = inputValue.trim();
    if (!trimmedInput || isLoading) return;

    // Clear error and add user message
    setError(null);
    const userMessage = {
      id: `msg-${Date.now()}`,
      role: 'user',
      content: trimmedInput,
      timestamp: new Date()
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    // Add "thinking" indicator
    const thinkingMessage = {
      id: `msg-thinking-${Date.now()}`,
      role: 'assistant',
      content: 'El asistente está procesando tu mensaje...',
      timestamp: new Date(),
      isThinking: true
    };
    setMessages((prev) => [...prev, thinkingMessage]);

    // Fetch context data in parallel
    let contextData = null;
    try {
      const [poisRes, eventsRes, matchesRes] = await Promise.all([
        fetch(`${API_BASE}/pois`).catch(() => null),
        fetch(`${API_BASE}/events`).catch(() => null),
        fetch(`${API_BASE}/match/urn:ngsi-ld:TouristProfile:SICUE00001`).catch(() => null)
      ]);

      const pois = poisRes?.ok ? (await poisRes.json()).pois?.slice(0, 5) || [] : [];
      const events = eventsRes?.ok ? (await eventsRes.json()).events?.slice(0, 5) || [] : [];
      const matches = matchesRes?.ok ? (await matchesRes.json()).slice(0, 3) || [] : [];

      contextData = {
        pois,
        events,
        matches,
        user_profile: null // Could be populated from app state in future
      };
    } catch (err) {
      // If context gathering fails, continue without context
      console.warn('[ChatWidget] Failed to fetch context data:', err);
      contextData = { pois: [], events: [], matches: [], user_profile: null };
    }

    // Create AbortController with 200-second timeout
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 200000);

    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          message: trimmedInput,
          user_id: 'urn:ngsi-ld:TouristProfile:SICUE00001',
          context: contextData
        }),
        signal: controller.signal
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        let userFriendlyError = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        
        // Differentiate error messages by HTTP status
        if (response.status === 504) {
          userFriendlyError = errorData.detail || "LM Studio tardó demasiado en responder. Intenta con un mensaje más corto.";
        } else if (response.status === 503) {
          userFriendlyError = errorData.detail || "El asistente de IA no está disponible en este momento.";
        } else if (response.status === 502) {
          userFriendlyError = "Error al conectar con el asistente. Por favor, intenta de nuevo.";
        } else if (response.status === 500) {
          userFriendlyError = "Error interno del servidor. Por favor, intenta de nuevo más tarde.";
        }
        
        throw new Error(userFriendlyError);
      }

      const data = await response.json();
      
      // Remove thinking message and add actual response
      setMessages((prev) => prev.filter(msg => !msg.isThinking));
      
      const assistantMessage = {
        id: `msg-${Date.now()}`,
        role: 'assistant',
        content: data.response,
        timestamp: new Date(),
        thinkingTime: data.thinking_time
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      clearTimeout(timeoutId);
      
      // Remove thinking message
      setMessages((prev) => prev.filter(msg => !msg.isThinking));
      
      let userFriendlyError = 'Error al procesar tu mensaje. Intenta de nuevo.';
      
      // Differentiate error types
      if (err.name === 'AbortError') {
        userFriendlyError = 'El asistente tardó demasiado en responder. Intenta con un mensaje más corto.';
      } else if (err.message) {
        // Use error message from server (already user-friendly from above)
        userFriendlyError = err.message;
      }
      
      setError(userFriendlyError);

      // Add error message to chat
      const errorMessage = {
        id: `msg-${Date.now()}`,
        role: 'system',
        content: userFriendlyError,
        timestamp: new Date()
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  }, [inputValue, isLoading]);

  const handleKeyPress = useCallback(
    (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSendMessage();
      }
    },
    [handleSendMessage]
  );

  if (!isOpen) {
    return (
      <button
        onClick={() => setIsOpen(true)}
        className="fixed bottom-6 right-6 z-40 rounded-full bg-gradient-to-br from-blue-600 via-cyan-500 to-emerald-400 p-4 text-white shadow-lg transition-all hover:-translate-y-1 hover:shadow-xl"
        title="Abrir asistente de IA"
        aria-label="Abrir asistente de IA"
      >
        <MessageCircle className="h-6 w-6" />
      </button>
    );
  }

  return (
    <div className="fixed bottom-6 right-6 z-50 flex w-96 flex-col rounded-2xl bg-white shadow-2xl" style={{ maxHeight: '600px' }}>
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200 bg-gradient-to-r from-blue-600 via-cyan-500 to-emerald-400 px-4 py-3 text-white rounded-t-2xl">
        <div className="flex items-center gap-2">
          <MessageCircle className="h-5 w-5" />
          <h2 className="font-semibold">AI Assistant</h2>
        </div>
        <button
          onClick={() => setIsOpen(false)}
          className="rounded p-1 hover:bg-white/20 transition-colors"
          title="Cerrar asistente"
          aria-label="Cerrar asistente"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Messages Container */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-xs rounded-lg px-3 py-2 text-sm ${
                msg.role === 'user'
                  ? 'bg-gradient-to-r from-blue-600 to-cyan-500 text-white rounded-br-none'
                  : msg.role === 'system'
                  ? 'bg-red-100 text-red-700 border border-red-300'
                  : 'bg-white text-slate-700 border border-slate-200 rounded-bl-none'
              }`}
            >
              <p className="whitespace-pre-wrap break-words">{msg.content}</p>
              {msg.thinkingTime && (
                <p className="mt-1 text-xs opacity-70">
                  ⏱️ {msg.thinkingTime.toFixed(2)}s
                </p>
              )}
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
            <div className="rounded-lg bg-white border border-slate-200 rounded-bl-none px-3 py-2 flex items-center gap-2 text-slate-500">
              <Loader className="h-4 w-4 animate-spin" />
              <span className="text-sm">El asistente está pensando...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Error Display */}
      {error && (
        <div className="border-t border-slate-200 bg-red-50 px-4 py-3 flex items-start gap-2 text-sm text-red-700">
          <AlertCircle className="h-5 w-5 mt-0.5 flex-shrink-0" />
          <p className="flex-1">{error}</p>
          <button
            onClick={() => setError(null)}
            className="hover:text-red-900 font-semibold"
          >
            ✕
          </button>
        </div>
      )}

      {/* Input Container */}
      <div className="border-t border-slate-200 bg-white px-4 py-3 rounded-b-2xl">
        <div className="flex items-end gap-2">
          <textarea
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Escribe tu pregunta..."
            disabled={isLoading}
            rows={1}
            className="flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200 disabled:bg-slate-50 disabled:text-slate-400"
            style={{ maxHeight: '100px' }}
          />
          <button
            onClick={handleSendMessage}
            disabled={isLoading || !inputValue.trim()}
            className="rounded-lg bg-gradient-to-r from-blue-600 to-cyan-500 p-2 text-white transition-all hover:from-blue-700 hover:to-cyan-600 disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
            title="Enviar mensaje"
            aria-label="Enviar mensaje"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export default ChatWidget;
