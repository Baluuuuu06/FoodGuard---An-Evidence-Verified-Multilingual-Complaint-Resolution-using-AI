import React, { useCallback, useEffect, useState } from 'react';

/**
 * Accessible right-edge resize handle for adjusting sidebar width (220px–340px).
 * Supports pointer dragging (without text selection or transition stutter) and
 * keyboard arrow resizing.
 */
export default function SidebarResizeHandle({ width, minWidth = 220, maxWidth = 340, defaultWidth = 260, onChangeWidth, onDragStateChange }) {
  const [dragging, setDragging] = useState(false);

  const stopDrag = useCallback(() => {
    setDragging(false);
    onDragStateChange?.(false);
    document.documentElement.classList.remove('fg-resizing');
  }, [onDragStateChange]);

  useEffect(() => {
    if (!dragging) return;
    const onMove = (e) => {
      const clamped = Math.min(maxWidth, Math.max(minWidth, Math.round(e.clientX)));
      onChangeWidth(clamped);
    };
    const onUp = () => stopDrag();
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }, [dragging, minWidth, maxWidth, onChangeWidth, stopDrag]);

  const startDrag = (e) => {
    e.preventDefault();
    setDragging(true);
    onDragStateChange?.(true);
    document.documentElement.classList.add('fg-resizing');
  };

  const onKeyDown = (e) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      onChangeWidth(Math.min(maxWidth, width + 12));
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      onChangeWidth(Math.max(minWidth, width - 12));
    } else if (e.key === 'Home') {
      e.preventDefault();
      onChangeWidth(defaultWidth);
    }
  };

  return (
    <div
      role="separator"
      tabIndex={0}
      aria-orientation="vertical"
      aria-label="Resize sidebar width"
      aria-valuemin={minWidth}
      aria-valuemax={maxWidth}
      aria-valuenow={width}
      title="Drag to resize sidebar (double-click or Home key to reset)"
      onPointerDown={startDrag}
      onDoubleClick={() => onChangeWidth(defaultWidth)}
      onKeyDown={onKeyDown}
      className={`group absolute top-0 right-0 w-1.5 h-full cursor-col-resize z-20 flex items-center justify-center focus:outline-none`}
    >
      <div
        className={`w-[2px] h-full transition-colors duration-150 ${
          dragging
            ? 'bg-emerald-500'
            : 'bg-transparent group-hover:bg-emerald-500/60 group-focus-visible:bg-emerald-500'
        }`}
      />
    </div>
  );
}
