import { downloadUrl, sidecarUrl } from "../lib/api";
import {
  classNames,
  familyTone,
  formatBytes,
  shortHash,
} from "../lib/format";
import type { Inspect } from "../lib/types";
import { Icon } from "./Icon";
import { Menu } from "./Menu";

export function FileHeader({
  inspect,
  onDelete,
  onRefresh,
}: {
  inspect: Inspect;
  onDelete: () => void;
  onRefresh: () => void;
}) {
  const { file } = inspect;
  const metaBits: string[] = [formatBytes(file.size), file.mime];
  if (file.dimensions) {
    metaBits.push(`${file.dimensions.width} × ${file.dimensions.height}`);
  }
  if (file.pageCount) metaBits.push(`${file.pageCount} pages`);
  metaBits.push(`v${inspect.versions[inspect.versions.length - 1]?.n ?? 0}`);

  return (
    <div className="file-header">
      <div className="file-title-wrap">
        <span className={classNames("file-type", familyTone(file.family))}>
          {file.fileType}
        </span>
        <div className="file-title-text">
          <h2 className="file-name" title={file.name}>
            {file.name}
          </h2>
          <div className="file-meta mono">
            {metaBits.map((bit, index) => (
              <span
                key={`${bit}-${index}`}
                className={classNames(
                  "file-meta-bit",
                  index === 1 && "file-mime",
                )}
              >
                {index > 0 ? <span className="meta-dot" /> : null}
                {bit}
              </span>
            ))}
            <span className="file-meta-bit file-sha">
              <span className="meta-dot" />
              <span title={file.sha256}>sha {shortHash(file.sha256, 10)}</span>
            </span>
          </div>
        </div>
      </div>

      <div className="file-actions">
        <a
          className="btn btn-primary"
          href={downloadUrl(file.id)}
          download={file.name}
          title="Download the current edited file. The original file on your device is unchanged."
        >
          <Icon name="download" size={16} />
          Download edited
        </a>
        <Menu
          items={[
            {
              label: "Download original",
              icon: "history",
              onClick: () => {
                window.location.href = downloadUrl(file.id, 0);
              },
            },
            {
              label: "Export XMP sidecar",
              icon: "xmp",
              onClick: () => {
                window.location.href = sidecarUrl(file.id);
              },
            },
            {
              label: "Refresh metadata",
              icon: "refresh",
              onClick: onRefresh,
            },
            {
              label: "Delete file",
              icon: "trash",
              danger: true,
              onClick: onDelete,
            },
          ]}
        />
      </div>
    </div>
  );
}
