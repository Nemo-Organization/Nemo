// Shared actor, account, recipient, and demo session DTOs (OpenAPI v1.4).

export type ActorRoleDto = "CUSTOMER" | "OPERATOR";

export type ActorDto = {
  id: string;
  role: ActorRoleDto;
  display_name: string;
};

export type AccountDto = {
  id: string;
  display_name: string;
  bank_code: string;
  masked_identifier: string;
  balance_vnd: number;
  reserved_vnd: number;
  available_vnd: number;
};

export type MeDto = {
  sandbox_id: string;
  actor: ActorDto;
  accounts: AccountDto[];
  actor_csrf_token: string;
};

export type AuthModeDto = {
  mode: "demo" | "judge";
};

export type JudgeLoginDto = {
  username: string;
  password: string;
};

export type DemoScenarioDto =
  | "MAIN_REFUND"
  | "FALSE_POSITIVE"
  | "INSUFFICIENT_EVIDENCE";

export type BootstrapDto = {
  sandbox_id: string;
  scenario: DemoScenarioDto;
  expires_at: string;
  actors: ActorDto[];
  current_actor: ActorDto;
  controller_csrf_token: string;
  actor_csrf_token: string;
};

export type RecipientDto = {
  id: string;
  display_name: string;
  bank_code: string;
  masked_identifier: string;
};
