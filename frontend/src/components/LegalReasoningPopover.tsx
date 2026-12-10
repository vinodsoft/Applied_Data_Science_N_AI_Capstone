import { useState } from "react";
import type { ReactNode } from "react";
import { Trace, TraceIcon, TraceLine, TraceTitle } from "@/components/ui/trace";
import {
  HoverCard,
  HoverCardTrigger,
  HoverCardContent,
} from "@/components/ui/hover-card";
import {
  LoaderCircleIcon,
  CircleCheckIcon,
  AlertTriangleIcon,
  InfoIcon,
} from "lucide-react";

export interface Message {
  id: string | number;
  time: string;
  text: ReactNode;
  type?: undefined | "success" | "error" | "citation" | "complete";
}

interface LegalReasoningPopoverProps {
  messages?: Message[];
  isProcessing?: boolean;
}

const getMessageText = (
  message: Message | null | undefined,
  isProcessing: boolean,
): ReactNode => {
  if (!isProcessing) {
    return null;
  }

  return message?.text ?? null;
};

const getMessageType = (message: Message | null | undefined) => {
  if (!message) {
    return "running" as const;
  }

  if (message.type === "error") {
    return "error" as const;
  }

  return "running" as const;
};

export default function LegalReasoningPopover({
  messages = [],
  isProcessing = false,
}: LegalReasoningPopoverProps) {
  const [open, setOpen] = useState<boolean>(false);

  const isOpen = isProcessing && open;
  const activeMessages = isProcessing ? messages : [];
  const latestMessage = activeMessages[0] ?? null;

  return (
    <HoverCard open={isOpen} onOpenChange={setOpen}>
      <HoverCardTrigger
        className="h-9 w-full max-w-[380px] justify-between"
        onMouseEnter={() => {
          if (isProcessing) setOpen(true);
        }}
        onMouseLeave={() => setOpen(false)}
      >
        <Trace>
          <TraceLine
            status={isProcessing ? getMessageType(latestMessage) : "pending"}
            className="w-full"
          >
            {isProcessing && (
              <TraceIcon>
                {latestMessage?.type === "success" ? (
                  <CircleCheckIcon className="text-emerald-600" />
                ) : latestMessage?.type === "error" ? (
                  <AlertTriangleIcon className="text-amber-600" />
                ) : (
                  <LoaderCircleIcon className="animate-spin" />
                )}
              </TraceIcon>
            )}
            {isProcessing && (
              <TraceTitle>
                {getMessageText(latestMessage, isProcessing)}
              </TraceTitle>
            )}
          </TraceLine>
        </Trace>
      </HoverCardTrigger>

      <HoverCardContent
        align="start"
        side="bottom"
        sideOffset={4}
        className="w-[380px] max-w-[calc(100vw-24px)] rounded-xl border-slate-200 bg-white p-2 text-slate-800 shadow-xl"
        onMouseEnter={() => {
          if (isProcessing) setOpen(true);
        }}
        onMouseLeave={() => setOpen(false)}
      >
        {/* All Messages */}
        <div className="modern-scrollbar mt-0 max-h-[300px] min-h-0 flex-1 overflow-y-auto overflow-x-hidden">
          <Trace>
            {activeMessages.map((message, index) => {
              const isLatest = index === 0;

              const rowStyle =
                message.type === "success"
                  ? "bg-emerald-50 text-emerald-800 p-2 flex items-start"
                  : message.type === "error"
                    ? "bg-amber-50 text-amber-800 p-2 flex items-start"
                    : isLatest
                      ? "border border-indigo-100 bg-indigo-50/60 text-slate-700 p-2 flex items-start"
                      : "bg-slate-50 text-slate-600 p-2 flex items-start";

              const renderIcon = () => {
                switch (message.type) {
                  case "success":
                    return <CircleCheckIcon className="text-emerald-600" />;
                  case "error":
                    return <AlertTriangleIcon className="text-amber-600" />;
                  default:
                    return (
                      <InfoIcon
                        className={
                          isLatest ? "text-indigo-600" : "text-slate-400"
                        }
                      />
                    );
                }
              };

              return (
                <TraceLine
                  key={message.id}
                  className={`${rowStyle} w-full`}
                >
                  <TraceIcon>{renderIcon()}</TraceIcon>
                  <TraceTitle className="flex flex-col sm:flex-row sm:items-baseline gap-1 sm:gap-2 min-w-0 w-full">
                    <span className="min-w-0 flex-1 break-words whitespace-pre-wrap font-mono text-xs leading-5">
                      {message.text}
                    </span>
                  </TraceTitle>
                </TraceLine>
              );
            })}
          </Trace>
        </div>

      </HoverCardContent>
    </HoverCard>
  );
}
