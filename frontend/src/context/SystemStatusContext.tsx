import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { api } from '../lib/api';
import type { ModelInfo, SystemHealth } from '../lib/types';

export type SystemStatus = 'checking' | 'ready' | 'ai_offline' | 'backend_offline';

interface SystemSnapshot {
  status: SystemStatus;
  model: ModelInfo | null;
}

interface SystemContextValue extends SystemSnapshot {
  refresh: () => void;
}

const SystemStatusContext = createContext<SystemContextValue | null>(null);

interface HealthAi {
  model_loaded?: boolean;
  model_name?: string;
}

export function SystemStatusProvider({ children }: { children: ReactNode }) {
  const [snapshot, setSnapshot] = useState<SystemSnapshot>({ status: 'checking', model: null });
  const lastChecked = useRef(0);

  const refresh = useCallback(async () => {
    lastChecked.current = Date.now();
    try {
      const health: SystemHealth = await api.systemHealth();
      if (!health.ai_service_reachable) {
        setSnapshot({ status: 'ai_offline', model: null });
        return;
      }
      const ai = (health.ai ?? {}) as HealthAi;
      let model: ModelInfo | null = null;
      try {
        model = await api.modelInfo();
      } catch {
        model = null;
      }
      const loaded = ai.model_loaded !== false && model?.model_loaded !== false;
      setSnapshot({ status: loaded ? 'ready' : 'ai_offline', model });
    } catch {
      setSnapshot({ status: 'backend_offline', model: null });
    }
  }, []);

  useEffect(() => {
    void refresh();
    const checkIfStale = () => {
      if (Date.now() - lastChecked.current > 30000) void refresh();
    };
    const onVisibility = () => {
      if (document.visibilityState === 'visible') checkIfStale();
    };
    window.addEventListener('focus', checkIfStale);
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      window.removeEventListener('focus', checkIfStale);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [refresh]);

  const value = useMemo<SystemContextValue>(() => ({ ...snapshot, refresh }), [snapshot, refresh]);

  return <SystemStatusContext.Provider value={value}>{children}</SystemStatusContext.Provider>;
}

export function useSystemStatus(): SystemContextValue {
  const context = useContext(SystemStatusContext);
  if (!context) throw new Error('useSystemStatus must be used inside SystemStatusProvider');
  return context;
}
