import "@testing-library/jest-dom/vitest";

import { cleanup, configure } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// A busy machine must not turn a slow test into a failed one.
configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
});

// Layout and sound are the browser's business; jsdom has neither.
class NoLayout implements ResizeObserver {
  observe = () => undefined;
  unobserve = () => undefined;
  disconnect = () => undefined;
}
globalThis.ResizeObserver = NoLayout;
Object.defineProperty(document, "fonts", { value: { ready: Promise.resolve() } });
Element.prototype.scrollIntoView = () => undefined;
Range.prototype.getClientRects = () => [new DOMRect()] as unknown as DOMRectList;
Object.assign(HTMLDialogElement.prototype, {
  showModal(this: HTMLDialogElement) {
    this.open = true;
  },
  close(this: HTMLDialogElement) {
    this.open = false;
  },
});
URL.createObjectURL = () => "blob:sound";
URL.revokeObjectURL = () => undefined;
HTMLMediaElement.prototype.play = function (this: HTMLMediaElement) {
  this.dispatchEvent(new Event("playing"));
  return Promise.resolve();
};
HTMLMediaElement.prototype.pause = function (this: HTMLMediaElement) {
  this.dispatchEvent(new Event("pause"));
};
