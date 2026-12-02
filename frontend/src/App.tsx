import { useState } from "react";
import Chat from "./components/Chat";
import ConversationList from "./components/ConversationList";
import DocumentPanel from "./components/DocumentPanel";

const KEY = "activeConversation";

export default function App() {
  const [selected, setSelected] = useState<string[]>([]);
  const [activeId, setActiveId] = useState<string | null>(() => localStorage.getItem(KEY));
  const [chatKey, setChatKey] = useState(0);   // changing this remounts <Chat>
  const [version, setVersion] = useState(0);   // changing this reloads the sidebar

  function open(id: string | null) {
    setActiveId(id);
    id ? localStorage.setItem(KEY, id) : localStorage.removeItem(KEY);
    setChatKey(k => k + 1);
  }

  return (
    <div className="grid h-screen grid-cols-[240px_300px_1fr]">
      <ConversationList
        activeId={activeId}
        version={version}
        onSelect={open}
        onNew={() => open(null)}
        onDeleted={id => id === activeId && open(null)}
      />
      <DocumentPanel selected={selected} onSelect={setSelected} /> <Chat
        key={chatKey}
        docIds={selected}
        conversationId={activeId}
        onNew={() => open(null)}
        onActivity={id => {
          // a new chat just got an id: remember it WITHOUT remounting (that would wipe the stream)
          setActiveId(id);
          localStorage.setItem(KEY, id);
          setVersion(v => v + 1);
        }}
      />
    </div>
  );
}