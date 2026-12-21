import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
// Bricolage Grotesque with its weight, width and optical size axes (the cote needs font-stretch: 75%).
import '@fontsource-variable/bricolage-grotesque/standard.css';
// Newsreader, italic only: the voice of someone else.
import '@fontsource-variable/newsreader/wght-italic.css';
import './styles/base.css';
import './styles/home.css';
import './styles/panel.css';
import './styles/verification.css';
import './styles/method.css';
import './styles/firm.css';
import { App } from './App';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
