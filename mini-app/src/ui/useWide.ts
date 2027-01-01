import { useSyncExternalStore } from "react";
import { isWide, watchWide } from "@/features/shell/app-store";

/** True where the three columns fit. */
export const useWide = () => useSyncExternalStore(watchWide, isWide);
