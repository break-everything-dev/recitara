import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "./Button";
import { copyText } from "./copyText";
import { notifyProblem } from "./noticeStore";

interface CopyButtonProps {
  text: string;
  children: string;
  look?: "solid" | "outline" | "quiet";
  size?: "small" | "medium";
  onCopied?: () => void;
}

export function CopyButton({ text, children, look, size, onCopied }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 3000);
    return () => clearTimeout(timer);
  }, [copied]);
  const copy = async () => {
    if (await copyText(text)) {
      setCopied(true);
      onCopied?.();
    } else {
      notifyProblem(new Error("The browser did not allow copying. Select the text and copy it."));
    }
  };
  return (
    <Button
      {...(look ? { look } : {})}
      {...(size ? { size } : {})}
      icon={copied ? <Check aria-hidden /> : <Copy aria-hidden />}
      onClick={() => void copy()}
    >
      {copied ? "Copied" : children}
    </Button>
  );
}
