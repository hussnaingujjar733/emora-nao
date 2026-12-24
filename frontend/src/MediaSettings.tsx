import { useEffect, useRef, useState } from 'react';

type Props = {
  microphoneId: string;
  onMicrophoneChange: (id: string) => void;
  microphoneBusy: boolean;
  recording: boolean;
  disabled?: boolean;
};

function deviceOptions(devices: MediaDeviceInfo[], kind: 'audioinput' | 'videoinput', id: string, label: string) {
  const choices = devices.filter(device => device.kind === kind && device.deviceId
    && device.deviceId !== 'default' && device.deviceId !== 'communications');
  return <>
    <option value="">Default {label.toLowerCase()}</option>
    {id && !choices.some(device => device.deviceId === id) &&
      <option value={id}>Selected {label.toLowerCase()} unavailable</option>}
    {choices.map((device, index) => <option key={device.deviceId} value={device.deviceId}>
      {device.label || label + ' ' + (index + 1)}
    </option>)}
  </>;
}

export function MediaSettings({ microphoneId, onMicrophoneChange, microphoneBusy, recording, disabled }: Props) {
  const media = navigator.mediaDevices;
  const supported = window.isSecureContext && typeof media?.getUserMedia === 'function';
  const [open, setOpen] = useState(false);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [cameraId, setCameraId] = useState('');
  const [cameraOn, setCameraOn] = useState(false);
  const [cameraReady, setCameraReady] = useState(false);
  const [error, setError] = useState('');
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (!open || !supported || typeof media.enumerateDevices !== 'function') return;
    let active = true;
    let revision = 0;
    function refresh() {
      const request = ++revision;
      void media.enumerateDevices().then(items => {
        if (active && request === revision) setDevices(items);
      }).catch(() => {
        if (active && request === revision) setDevices([]);
      });
    }
    refresh();
    media.addEventListener('devicechange', refresh);
    return () => {
      active = false;
      media.removeEventListener('devicechange', refresh);
    };
  }, [open, supported, media, recording, cameraReady]);

  useEffect(() => {
    if (!open || !cameraOn || !supported || disabled) return;
    const preview = video.current;
    let active = true;
    let stream: MediaStream | undefined;
    setCameraReady(false);
    void media.getUserMedia({
      video: { width: { ideal: 480 }, ...(cameraId ? { deviceId: { exact: cameraId } } : {}) },
      audio: false,
    }).then(capture => {
      if (!active || !preview) {
        capture.getTracks().forEach(track => track.stop());
        return;
      }
      stream = capture;
      preview.srcObject = capture;
      setCameraReady(true);
      for (const track of capture.getVideoTracks()) {
        track.addEventListener('ended', () => {
          if (!active) return;
          setError('The camera disconnected. Select a camera and try again.');
          setCameraOn(false);
        }, { once: true });
      }
    }).catch((failure: unknown) => {
      if (!active) return;
      const reason = failure instanceof DOMException ? failure.name : '';
      setError(reason === 'NotAllowedError' ? 'Camera permission was denied. Allow access in your browser and try again.'
        : 'Could not open the camera. Check the connection or select the default camera.');
      setCameraOn(false);
    });
    return () => {
      active = false;
      if (preview) preview.srcObject = null;
      stream?.getTracks().forEach(track => track.stop());
    };
  }, [open, cameraOn, cameraId, supported, disabled, media]);

  useEffect(() => {
    if (disabled) setCameraOn(false);
  }, [disabled]);

  if (!supported) return null;
  return <details className="media-settings" onToggle={event => {
    const expanded = event.currentTarget.open;
    setOpen(expanded);
    if (!expanded) {
      setCameraOn(false);
      setCameraReady(false);
    }
  }}>
    <summary>Microphone and camera</summary>
    <div className="speaker-camera">
      <div className="audio-controls">
        <label>Microphone <select value={microphoneId} disabled={microphoneBusy || disabled}
          onChange={event => onMicrophoneChange(event.target.value)}>
          {deviceOptions(devices, 'audioinput', microphoneId, 'Microphone')}
        </select></label>
        <label>Camera <select value={cameraId} disabled={disabled}
          onChange={event => { setError(''); setCameraId(event.target.value); }}>
          {deviceOptions(devices, 'videoinput', cameraId, 'Camera')}
        </select></label>
        <button className="secondary" type="button" aria-pressed={cameraOn} disabled={disabled}
          onClick={() => { setError(''); setCameraReady(false); setCameraOn(!cameraOn); }}>
          {cameraOn ? 'Turn off my camera' : 'Show my camera'}
        </button>
      </div>
      {cameraOn && open && !disabled && <>
        <video ref={video} autoPlay playsInline muted aria-label="Local webcam preview" />
        <p role="status">{cameraReady ? 'Camera preview stays on this device.' : 'Opening camera…'}</p>
      </>}
      {error && <p role="alert" className="error">{error}</p>}
    </div>
  </details>;
}
