import type { Ref } from "react";

import type { Cast, Chapter, ChapterScript, NewCue, Segment } from "@/api/types";
import { notify } from "@/components/noticeStore";
import {
  addCue,
  changeCue,
  changeLine,
  changeScene,
  removeCue,
  type ScriptChange,
} from "@/model/scriptChanges";

import { CueEditor, NewCueEditor } from "./CueEditor";
import { LineEditor } from "./LineEditor";
import { type OpenNote, sceneAnchor } from "./openNote";
import { SceneEditor } from "./SceneEditor";

interface MarginEditorProps {
  chapter: Chapter;
  cast: Cast;
  script: ChapterScript;
  note: OpenNote | null;
  busy: boolean;
  onChange: (change: ScriptChange, done?: () => void) => void;
  onConfirm: (segment: Segment) => void;
  onOpen: (note: OpenNote) => void;
  onClose: () => void;
  ref: Ref<HTMLDivElement>;
}

/** The one note that can be written in at a time. */
export function MarginEditor({ note, ref, ...rest }: MarginEditorProps) {
  return <div ref={ref}>{note && <Editor note={note} {...rest} />}</div>;
}

type EditorProps = Omit<MarginEditorProps, "note" | "ref"> & { note: OpenNote };

function Editor(props: EditorProps) {
  const { chapter, cast, script, note, busy, onChange, onConfirm, onOpen, onClose } = props;
  switch (note.kind) {
    case "line": {
      const segment = script.segments.find((s) => s.id === note.id);
      return segment ? (
        <LineEditor
          key={segment.id}
          {...{ chapter, cast, script, segment, onOpen, onClose }}
          onChange={(patch) => onChange(changeLine(segment, patch))}
          onConfirm={() => onConfirm(segment)}
        />
      ) : null;
    }
    case "scene": {
      const scene = script.scenes.find((s) => s.id === note.id);
      return scene ? (
        <SceneEditor
          key={scene.id}
          scene={scene}
          anchor={sceneAnchor(script, scene)}
          onChange={(change) => onChange(changeScene(scene, change))}
          onClose={onClose}
        />
      ) : null;
    }
    case "cue": {
      const cue = script.cues.find((c) => c.id === note.id);
      return cue ? (
        <CueEditor
          key={cue.id}
          {...{ chapter, cue, onClose }}
          onChange={(change) => onChange(changeCue(cue, change))}
          onRemove={() => {
            const { at, until, sound, level } = cue;
            onChange(removeCue(cue));
            onClose();
            notify(`Removed: ${sound}.`, {
              label: "Put it back",
              run: () => onChange(addCue({ at, until, sound, level })),
            });
          }}
        />
      ) : null;
    }
    case "new": {
      const line = script.segments.find((s) => s.id === note.line);
      return line ? (
        <NewCueEditor
          key={`${line.id} ${note.words?.start ?? ""}`}
          {...{ chapter, line, busy, onClose }}
          anchor={line.id}
          words={note.words}
          onAdd={(cue: NewCue) => onChange(addCue(cue), onClose)}
        />
      ) : null;
    }
  }
}
