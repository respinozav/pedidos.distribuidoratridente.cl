import React, { useEffect, useRef, useState } from "react";

/**
 * Hook de retardo inteligente para indicadores de carga en vista.
 * Evita parpadeos en consultas rápidas (< delayMs) y asegura una transición suave
 * cuando el loading alcanza a mostrarse (>= minVisibleMs).
 */
export function useDelayedLoading(loading, { delayMs = 450, minVisibleMs = 280 } = {}) {
  const [visible, setVisible] = useState(false);
  const shownAtRef = useRef(0);
  const showTimerRef = useRef(null);
  const hideTimerRef = useRef(null);

  useEffect(() => {
    if (showTimerRef.current) {
      clearTimeout(showTimerRef.current);
      showTimerRef.current = null;
    }
    if (hideTimerRef.current) {
      clearTimeout(hideTimerRef.current);
      hideTimerRef.current = null;
    }

    if (loading) {
      if (!visible) {
        showTimerRef.current = setTimeout(() => {
          shownAtRef.current = Date.now();
          setVisible(true);
          showTimerRef.current = null;
        }, delayMs);
      }
    } else if (visible) {
      const elapsed = Date.now() - shownAtRef.current;
      const remaining = Math.max(0, minVisibleMs - elapsed);
      if (remaining > 0) {
        hideTimerRef.current = setTimeout(() => {
          setVisible(false);
          hideTimerRef.current = null;
        }, remaining);
      } else {
        setVisible(false);
      }
    }

    return () => {
      if (showTimerRef.current) clearTimeout(showTimerRef.current);
      if (hideTimerRef.current) clearTimeout(hideTimerRef.current);
    };
  }, [loading, delayMs, minVisibleMs, visible]);

  return visible;
}

function SkeletonPreview({ variant }) {
  if (variant === "dashboard") {
    return (
      <div className="view-skeleton-stack" aria-hidden="true">
        <div className="view-skeleton-kpis">
          {[0, 1, 2, 3].map((idx) => (
            <div className="view-skeleton-kpi" key={idx}>
              <span className="view-skeleton-line w-45 h-xs" />
              <span className="view-skeleton-line w-70 h-lg" />
              <span className="view-skeleton-line w-55 h-xs" />
            </div>
          ))}
        </div>
        <div className="view-skeleton-panels">
          {[0, 1].map((panel) => (
            <div className="view-skeleton-panel" key={panel}>
              <span className="view-skeleton-line w-40 h-md mb-3" />
              {[0, 1, 2, 3].map((row) => (
                <div className="view-skeleton-row" key={row}>
                  <span className="view-skeleton-dot" />
                  <span className="view-skeleton-line w-65 h-sm" />
                  <span className="view-skeleton-line w-20 h-sm ms-auto" />
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (variant === "cards") {
    return (
      <div className="view-skeleton-cards" aria-hidden="true">
        {[0, 1, 2, 3, 4, 5].map((card) => (
          <div className="view-skeleton-card" key={card}>
            <div className="view-skeleton-thumb" />
            <span className="view-skeleton-line w-35 h-xs" />
            <span className="view-skeleton-line w-85 h-md" />
            <span className="view-skeleton-line w-50 h-sm" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="view-skeleton-table" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div className="view-skeleton-table-row" key={row}>
          <span className="view-skeleton-avatar" />
          <div className="view-skeleton-col">
            <span className="view-skeleton-line w-55 h-sm" />
            <span className="view-skeleton-line w-30 h-xs" />
          </div>
          <span className="view-skeleton-line w-20 h-sm d-none d-md-block" />
          <span className="view-skeleton-line w-15 h-sm ms-auto" />
        </div>
      ))}
    </div>
  );
}

/**
 * Indicador de carga elegante encapsulado únicamente dentro de la vista activa.
 * Se muestra solo cuando la petición demora (>= delayMs) para no interferir
 * en cargas rápidas ni bloquear el menú lateral o la barra superior.
 */
export default function ViewLoading({
  loading,
  hasData = false,
  variant = "table",
  title = "Cargando información...",
  subtitle = "Optimizando consulta en la base de datos",
  delayMs = 450,
  minVisibleMs = 280,
}) {
  const show = useDelayedLoading(loading, { delayMs, minVisibleMs });

  if (!show) return null;

  const badgeCard = (
    <div className="view-loading-card" role="status" aria-live="polite">
      <div className="view-loading-orbital" aria-hidden="true">
        <span className="view-loading-ring view-loading-ring-outer" />
        <span className="view-loading-ring view-loading-ring-inner" />
        <span className="view-loading-core" />
      </div>
      <div className="view-loading-copy">
        <strong>{title}</strong>
        <span>{subtitle}</span>
      </div>
      <div className="view-loading-progress" aria-hidden="true">
        <span />
      </div>
    </div>
  );

  if (hasData) {
    return <div className="view-loading-overlay">{badgeCard}</div>;
  }

  return (
    <div className="view-loading-stage">
      <SkeletonPreview variant={variant} />
      <div className="view-loading-stage-floating">{badgeCard}</div>
    </div>
  );
}
