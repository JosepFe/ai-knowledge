// PreToolUse, opt-in ("guard": true in ~/.config/ai-knowledge/config.json).
// Denies infrastructure changes and secret-file reads (the user runs them), asks before local state changes
// and before commands that print secrets. It never allows: auto-approving is the permission list's job.
const fs = require('fs');
const os = require('os');
const path = require('path');

const CONFIG = process.env.AI_KNOWLEDGE_CONFIG || path.join(os.homedir(), '.config', 'ai-knowledge', 'config.json');
let cfg = {};
try { cfg = JSON.parse(fs.readFileSync(CONFIG, 'utf8')); } catch {}
if (cfg.guard !== true) process.exit(0);

let raw = '';
process.stdin.on('data', d => (raw += d)).on('end', () => {
  let e = {};
  try { e = JSON.parse(raw || '{}'); } catch { process.exit(0); }
  const tool = String(e.tool_name || '');
  const input = e.tool_input || {};
  const json = JSON.stringify(input);

  const decide = (decision, reason) => {
    process.stdout.write(JSON.stringify({
      hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: decision, permissionDecisionReason: `ai-knowledge guard: ${reason}` }
    }));
    process.exit(0);
  };

  // Output caps: deny unbounded reads; the model retries with a bound.
  const capped = (re, ok, why) => { if (re.test(tool) && !ok) decide('deny', `Output cap: ${why}`); };
  capped(/kubectl_logs$/i, input.tail <= 200 || input.since || input.sinceTime, 'pass tail <= 200, or since.');
  capped(/get_pipeline_job_output$/i, input.limit <= 300, 'pass limit <= 300 (lines from the end); page back with offset.');
  capped(/search_code$/i, input.perPage <= 20, 'pass perPage <= 20 and only the fields you need.');

  // MCP tools that change a cluster or write data.
  if (/kubectl_(apply|delete|patch|scale|create|rollout)|helm_chart|node_management|kubernetes_cleanup|^cleanup$/i.test(tool)) {
    decide('deny', `${tool} changes the cluster. Output the command for the user to run.`);
  }
  if (/_write|update_dashboard|update_datasource|create_folder|create_datasource|exec_in_pod|port_forward|kubectl_generic/i.test(tool)) {
    decide('ask', `${tool} writes data or opens a session.`);
  }
  // Secret files: token folders, cloud credentials, editor history. Writing there is allowed (asked, not denied; /secrets saves through its own script).
  if (!/replace|create|edit|write/i.test(tool) && /(\.copilot|\.config[\\/]+ai-knowledge)[\\/]+local[\\/]+mcp|\.mcp-auth|\.copilot[\\/]+(mcp-config\.json|mcp-oauth-config)|Code[\\/]+User[\\/]+mcp\.json|\.aws[\\/]+(credentials|sso)|Code[\\/]+User[\\/]+History/i.test(json)) {
    decide('deny', 'secret files (MCP tokens, cloud credentials, editor history) are off-limits to the agent.');
  }

  const secretRead = /\bkubectl\b[^|;&\r\n]*\sget\s+secrets?\b|"(resourceType|kind|resource)"\s*:\s*"secrets?"|get-secret-value|get-parameters?\b[^|;&\r\n]*--with-decryption|\bvault\b[^|;&\r\n]*\s(read|kv\s+get)\b|\b(glab\s+variable|gh\s+secret)\b|keyvault\s+secret|pipeline_variables|\.(pfx|p12|key|pem|env)\b|credentials|kubeconfig|id_rsa/i;
  const shell = /terminal|bash|powershell|shell|call_aws/i.test(tool);
  if (!shell) {
    // A subagent brief is prose that may mention credentials; its own tool calls are checked on their own.
    if (!/subagent|^(Agent|Task)$/i.test(tool) && (secretRead.test(tool) || secretRead.test(json))) decide('ask', `${tool} may return secret material.`);
    process.exit(0);
  }

  let cmd = [input.command, input.cli_command, input.input, input.text].filter(Boolean).join('\n');
  if (!cmd.trim()) cmd = json;

  const deny = {
    'terraform/terragrunt apply, destroy, import or state change': /\b(terraform|terragrunt|tofu)\b[^|;&\r\n]*\s(apply|destroy|import|force-unlock|state\s+(rm|mv|push|replace-provider))\b/,
    'kubectl change': /\bkubectl\b[^|;&\r\n]*\s(apply|delete|patch|scale|edit|replace|drain|cordon|uncordon|annotate|label|taint|rollout\s+(restart|undo))\b/,
    'helm release change': /\bhelm\b[^|;&\r\n]*\s(install|upgrade|uninstall|rollback|delete)\b/,
    'Vault write': /\bvault\b[^|;&\r\n]*\s(write|delete|destroy|put|patch|enable|disable|tune)\b/
  };
  const ask = {
    'git state change': /\bgit\b[^|;&\r\n]*\s(push|commit|reset|rebase|checkout|switch|stash|cherry-pick|tag|merge|clean|restore)\b/,
    'AWS change': /\baws\b[^|;&\r\n]*\s(create|delete|put|update|modify|terminate|run|start|stop|attach|detach|reboot|remove|revoke|authorize|register|deregister)-[a-z]/,
    'S3 write': /\baws\s+s3\s+(rm|mv|cp|sync|rb|mb)\b/,
    'Alibaba change': /\baliyun\b[^|;&\r\n]*\s(Create|Delete|Modify|Update|Put|Remove|Attach|Detach|Stop|Start|Reboot)[A-Z]/,
    'recursive delete': /\brm\s+-[a-z]*r|Remove-Item\b[^|;&\r\n]*-Recurse/
  };
  for (const [name, re] of Object.entries(deny)) if (re.test(cmd)) decide('deny', `${name} is blocked. Output the command for the user to run.`);
  // Optional: AWS CLI must name the account, because the default profile may point anywhere.
  if (cfg.guard_require_aws_profile === true) {
    const unquoted = cmd.replace(/'[^']*'|"[^"]*"/g, '""');
    if (/(^|[;|&({])\s*aws(\.exe)?\s+(?!--version\b|help\b|configure\s+list)[a-z]/im.test(unquoted) && !/--profile[\s=]|AWS_PROFILE/i.test(cmd)) {
      decide('deny', 'AWS command without --profile. Add it and retry.');
    }
  }
  if (/\bkubectl\b[^|;&\r\n]*\slogs\b/i.test(cmd)) {
    const tail = Number((cmd.match(/--tail[= ](\d+)/) || [])[1]);
    if (!(tail <= 200) && !/--since(-time)?[= ]/.test(cmd)) decide('deny', 'Output cap: add --tail=200 or less, or --since=15m.');
  }
  // Read-looking commands that print a live credential: always an explicit confirmation.
  const credentialPrinters = /\baws\b[^|;&\r\n]*\s(ecr\s+get-login-password|ecr-public\s+get-login-password|eks\s+get-token|sts\s+(get-session-token|assume-role\S*|get-federation-token)|configure\s+export-credentials|codeartifact\s+get-authorization-token)\b|\b(terraform|terragrunt|tofu)\b[^|;&\r\n]*\s(output\b[^|;&\r\n]*-(json|raw)|show\b[^|;&\r\n]*-json)|\bhelm\b[^|;&\r\n]*\sget\s+(values|all|manifest)\b|\bkubectl\b[^|;&\r\n]*\sconfig\s+view\b[^|;&\r\n]*--raw|\bvault\b[^|;&\r\n]*\s(print\s+token|token\s+create)\b/i;
  if (credentialPrinters.test(cmd)) decide('ask', 'DANGER: this command prints a live credential into the output and the chat. Approve only if you really need it.');
  // Repos listed in local/guard-trusted-git.json (path prefixes, ~ allowed) skip the git ask for commit (no --amend) and merge --ff-only.
  const expand = p => p.replace(/^~/, os.homedir());
  let trusted = [];
  try { trusted = JSON.parse(fs.readFileSync(path.join(path.dirname(CONFIG), 'local', 'guard-trusted-git.json'), 'utf8')).map(expand); } catch {}
  const gitDir = expand((cmd.match(/\bgit\s+-C\s+"?([^\s"]+)/) || cmd.match(/\bcd\s+"?([^\s"&;]+)"?\s*&&/) || [])[1] || e.cwd || '');
  const gitOps = cmd.match(new RegExp(ask['git state change'].source + String.raw`[^|;&\r\n]*`, 'g')) || [];
  const trustedGit = gitOps.length > 0 && trusted.some(p => path.resolve(gitDir).startsWith(path.resolve(p)))
    && gitOps.every(s => /\s(commit(?![^|;&\r\n]*--amend)|merge\s+--ff-only)\b/.test(s));
  for (const [name, re] of Object.entries(ask)) if (re.test(cmd) && !(name === 'git state change' && trustedGit)) decide('ask', `${name}.`);
  if (secretRead.test(cmd)) decide('ask', 'command may print secret material.');
  if (/call_aws/i.test(tool) && /--profile[\s=]+prod\b/.test(cmd)) decide('ask', 'AWS MCP call against prod.');
});
