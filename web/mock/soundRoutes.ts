/** Changing what is heard around the voices, as the server allows it. */

import type { NewCue, SceneChange, SoundChange, SoundCue } from "../src/api/types";
import { type Handler, json, type Method, nothing, scriptOf } from "./call";

const decided = { basis: "user" as const, reason: "", evidence: [] };

export const soundRoutes: [Method, string, Handler][] = [
  [
    "POST",
    "/projects/:id/script/:n/cues",
    async (call) => {
      const script = scriptOf(call);
      const { level = null, ...wanted } = (await call.request.json()) as NewCue & SoundChange;
      const cue: SoundCue = { id: `own-${script.cues.length}`, level, ...wanted, ...decided };
      script.cues = [...script.cues, cue].toSorted((a, b) => a.at - b.at);
      script.sounds_edited = true;
      return json(cue, 201);
    },
  ],
  [
    "PATCH",
    "/projects/:id/script/:n/cues/:cue",
    async (call) => {
      const script = scriptOf(call);
      const cue = script.cues.find((c) => c.id === call.part("cue"));
      if (!cue) throw new Error("This sound is not in the script any more.");
      const changed = { ...cue, ...((await call.request.json()) as SoundChange), ...decided };
      script.cues = script.cues.map((c) => (c === cue ? changed : c));
      script.sounds_edited = true;
      return json(changed);
    },
  ],
  [
    "DELETE",
    "/projects/:id/script/:n/cues/:cue",
    (call) => {
      const script = scriptOf(call);
      script.cues = script.cues.filter((cue) => cue.id !== call.part("cue"));
      script.sounds_edited = true;
      return nothing();
    },
  ],
  [
    "PATCH",
    "/projects/:id/script/:n/scenes/:scene",
    async (call) => {
      const script = scriptOf(call);
      const scene = script.scenes.find((s) => s.id === call.part("scene"));
      if (!scene) throw new Error("This scene is not in the script any more.");
      const { ambience, ...place } = (await call.request.json()) as SceneChange;
      const beds = ambience?.map((bed) => {
        const same = scene.ambience.find((b) => b.sound === bed.sound && b.level === bed.level);
        return same ?? { ...bed, ...decided };
      });
      const changed = { ...scene, ...place, ambience: beds ?? scene.ambience };
      script.scenes = script.scenes.map((s) => (s === scene ? changed : s));
      script.sounds_edited = true;
      return json(changed);
    },
  ],
];
