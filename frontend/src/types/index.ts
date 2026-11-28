export * from "../../../shared/api-contracts/contracts";

export interface ComponentDetailDTO {
  component: import("../../../shared/api-contracts/contracts").ComponentDTO;
  source_excerpt: string;
  depends_on: import("../../../shared/api-contracts/contracts").DependencyEdgeDTO[];
  depended_on_by: import("../../../shared/api-contracts/contracts").DependencyEdgeDTO[];
}

export interface SecuritySettingsDTO {
  exclusion_policy: {
    excluded_dirs: string[];
    excluded_files: string[];
    excluded_extensions: string[];
  };
  max_file_bytes: number;
  max_scan_files: number;
  command_timeout_seconds: number;
  llm_configured: boolean;
  llm_model: string | null;
  auto_merge_enabled: boolean;
  auto_push_enabled: boolean;
}

export interface DemoProjectInfoDTO {
  name: string;
  root_path: string;
  exists: boolean;
  recommended_change_file: string;
}
