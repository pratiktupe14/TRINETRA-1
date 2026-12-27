import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App.jsx';
import { SettingsProvider } from './context/SettingsContext.jsx';
import { OperatorAuthProvider } from './context/OperatorAuthContext.jsx';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <SettingsProvider>
      <OperatorAuthProvider>
        <App />
      </OperatorAuthProvider>
    </SettingsProvider>
  </React.StrictMode>
);
