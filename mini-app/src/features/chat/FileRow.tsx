import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";
import { usePresence } from "@/ui/motion";

interface Props {
  files: File[];
  isLocked: boolean;
  onDrop: (file: File) => void;
}

/** The files that go with the message, above the field. */
export function FileRow({ files, isLocked, onDrop }: Props) {
  const [shown] = usePresence(files.length ? files : null, 300);
  return (
    <Fold isOpen={files.length > 0}>
      <div className="files slide">
        {shown?.map((file) => (
          <span key={`${file.name}-${String(file.size)}`}>
            <Icon name="doc" size={17} />
            <em>{file.name}</em>
            <button
              aria-label={`Remove ${file.name}`}
              disabled={isLocked}
              onClick={() => onDrop(file)}
            >
              <Icon name="x" size={14} />
            </button>
          </span>
        ))}
      </div>
    </Fold>
  );
}
