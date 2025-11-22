
import React, { useState, useEffect, useRef } from 'react';
import { sendMessage } from '../../services/orchestratorApi'; // Assuming this function exists

const OrchestratorChat = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (input.trim()) {
      const userMessage = { sender: 'user', text: input };
      setMessages(prev => [...prev, userMessage]);
      setInput('');

      try {
        // const response = await sendMessage(input); // Uncomment when API is ready
        const response = { sender: 'orchestrator', text: `Echo: ${input}` }; // Placeholder
        setMessages(prev => [...prev, response]);
      } catch (error) {
        const errorMessage = { sender: 'orchestrator', text: 'Error sending message.', isError: true };
        setMessages(prev => [...prev, errorMessage]);
      }
    }
  };

  return (
    <div className="flex flex-col h-[600px] border rounded-lg">
      <div className="flex-1 overflow-y-auto p-4">
        {messages.map((msg, index) => (
          <div key={index} className={`my-2 p-2 rounded-lg ${msg.sender === 'user' ? 'bg-blue-100 self-end' : msg.isError ? 'bg-red-100' : 'bg-gray-100'}`}>
            {msg.text}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>
      <div className="p-4 border-t">
        <div className="flex">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && handleSend()}
            className="flex-1 border rounded-l-lg p-2"
            placeholder="Type a command..."
          />
          <button onClick={handleSend} className="bg-blue-500 text-white px-4 py-2 rounded-r-lg hover:bg-blue-600">Send</button>
        </div>
      </div>
    </div>
  );
};

export default OrchestratorChat;
