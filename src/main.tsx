import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import { blockNativeMenu } from './app/nativeMenu';
import { dragByZones } from './app/windowDrag';
import { restoreLook } from './hooks/useTheme';
import './styles/base.css';

blockNativeMenu();
dragByZones();
restoreLook();

const root = document.getElementById('root');
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
