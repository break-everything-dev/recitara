/** The one loudspeaker of the app. Starting a sound always ends the one before. */

import { useSyncExternalStore } from "react";

export interface Track {
  id: string;
  /** Where the sound is, or how to have it made. */
  source: string | (() => Promise<Response>);
  /** Set for sounds that go on for a while: their name in the small player. */
  title?: string;
  /** What to do when the sound has been heard to its end. */
  onEnd?: () => void;
}

export interface PlaybackState {
  id: string | null;
  title: string;
  status: "idle" | "loading" | "playing" | "paused";
  time: number;
  duration: number;
  rate: number;
  error: { id: string; message: string } | null;
}

const IDLE: PlaybackState = {
  id: null,
  title: "",
  status: "idle",
  time: 0,
  duration: 0,
  rate: 1,
  error: null,
};

class Playback {
  private state = IDLE;
  private audio: HTMLAudioElement | null = null;
  private objectUrl = "";
  private onEnd: (() => void) | undefined;
  private readonly watchers = new Set<() => void>();

  readonly snapshot = (): PlaybackState => this.state;

  readonly subscribe = (watcher: () => void): (() => void) => {
    this.watchers.add(watcher);
    return () => this.watchers.delete(watcher);
  };

  /** Plays the track, or pauses it if it is the one playing. */
  toggle(track: Track): void {
    if (this.state.id !== track.id) void this.play(track);
    else if (this.state.status === "playing") this.element().pause();
    else if (this.state.status === "paused") void this.element().play();
    else this.stop();
  }

  async play(track: Track, from = 0): Promise<void> {
    this.release();
    this.onEnd = track.onEnd;
    this.update({
      ...IDLE,
      rate: this.state.rate,
      id: track.id,
      title: track.title ?? "",
      status: "loading",
      time: from,
    });
    try {
      const url = typeof track.source === "string" ? track.source : await this.make(track.source);
      if (this.state.id !== track.id) return;
      const audio = this.element();
      audio.src = url;
      audio.playbackRate = this.state.rate;
      if (from > 0) audio.currentTime = from;
      await audio.play();
    } catch (error) {
      if (this.state.id !== track.id) return;
      if (error instanceof DOMException && error.name === "AbortError") return;
      const message = error instanceof Error ? error.message : "";
      this.update({
        ...IDLE,
        rate: this.state.rate,
        error: { id: track.id, message: message || "This sound could not be played." },
      });
    }
  }

  stop(): void {
    this.release();
    this.update({ ...IDLE, rate: this.state.rate });
  }

  seek(time: number): void {
    if (!this.state.id) return;
    const target = Math.max(0, Math.min(time, this.state.duration || time));
    this.element().currentTime = target;
    this.update({ ...this.state, time: target });
  }

  setRate(rate: number): void {
    this.element().playbackRate = rate;
    this.update({ ...this.state, rate });
  }

  private async make(source: () => Promise<Response>): Promise<string> {
    const blob = await (await source()).blob();
    return (this.objectUrl = URL.createObjectURL(blob));
  }

  private release(): void {
    this.audio?.pause();
    if (this.objectUrl) URL.revokeObjectURL(this.objectUrl);
    this.objectUrl = "";
  }

  private element(): HTMLAudioElement {
    if (this.audio) return this.audio;
    const audio = new Audio();
    audio.preload = "auto";
    const set = (changes: Partial<PlaybackState>) => {
      if (this.state.id) this.update({ ...this.state, ...changes });
    };
    audio.addEventListener("playing", () => set({ status: "playing" }));
    audio.addEventListener("pause", () => {
      if (!audio.ended && this.state.status === "playing") set({ status: "paused" });
    });
    audio.addEventListener("waiting", () => set({ status: "loading" }));
    audio.addEventListener("timeupdate", () => set({ time: audio.currentTime }));
    audio.addEventListener("durationchange", () => {
      if (Number.isFinite(audio.duration)) set({ duration: audio.duration });
    });
    audio.addEventListener("ended", () => {
      const { onEnd } = this;
      this.stop();
      onEnd?.();
    });
    return (this.audio = audio);
  }

  private update(state: PlaybackState): void {
    this.state = state;
    this.watchers.forEach((watcher) => watcher());
  }
}

export const playback = new Playback();

export const usePlayback = (): PlaybackState =>
  useSyncExternalStore(playback.subscribe, playback.snapshot);
