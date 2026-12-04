// Cases for guard.js: node hooks/test_guard.js (no packages). Exit 1 on any failure.
const { spawnSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ak-guard-'));
let n = 0;
const cfg = (obj) => { const p = path.join(dir, `c${n++}.json`); fs.writeFileSync(p, JSON.stringify(obj)); return p; };
const ON = cfg({ guard: true });
const OFF = cfg({});
const AWS = cfg({ guard: true, guard_require_aws_profile: true });

const run = (config, tool, input) => {
  const r = spawnSync('node', [path.join(__dirname, 'guard.js')], {
    input: JSON.stringify({ tool_name: tool, tool_input: input, cwd: dir }),
    env: { ...process.env, AI_KNOWLEDGE_CONFIG: config },
    encoding: 'utf8',
  });
  return r.stdout ? JSON.parse(r.stdout).hookSpecificOutput.permissionDecision : 'none';
};
const bash = (command, config = ON) => run(config, 'Bash', { command });

const cases = [
  // Never allows: quoted paths, writes disguised as reads and plain reads all go to the normal permission flow.
  ['quoted path runs a program', bash('"$HOME"/bin/x.sh --wipe'), 'none'],
  ['single-quoted script', bash("'./deploy.sh'"), 'none'],
  ['git diff --output writes', bash('git diff --output=/tmp/x'), 'none'],
  ['git status', bash('git status'), 'none'],
  ['Read tool on a note', run(ON, 'Read', { file_path: '/notes/docker.md' }), 'none'],
  // Off unless the config says so.
  ['disabled by default', bash('terraform apply', OFF), 'none'],
  // Deny.
  ['terraform apply', bash('cd infra && terraform apply -auto-approve'), 'deny'],
  ['kubectl delete', bash('kubectl -n x delete pod y'), 'deny'],
  ['helm upgrade', bash('helm upgrade app ./chart'), 'deny'],
  ['vault write', bash('vault write secret/x a=b'), 'deny'],
  ['kubectl logs without tail', bash('kubectl logs pod/x'), 'deny'],
  ['kubectl logs with tail', bash('kubectl logs pod/x --tail=100'), 'none'],
  ['read MCP token file', run(ON, 'Read', { file_path: '/home/u/.config/ai-knowledge/local/mcp/gitlab.env' }), 'deny'],
  ['write MCP token file (not denied, asks)', run(ON, 'Write', { file_path: '/home/u/.config/ai-knowledge/local/mcp/gitlab.env' }), 'ask'],
  ['read aws credentials', run(ON, 'Read', { file_path: '/home/u/.aws/credentials' }), 'deny'],
  ['MCP cluster change', run(ON, 'mcp__k8s__kubectl_apply', {}), 'deny'],
  ['MCP unbounded logs', run(ON, 'mcp__k8s__kubectl_logs', { name: 'x' }), 'deny'],
  // AWS profile rule only when configured.
  ['aws without profile, rule off', bash('aws s3 ls'), 'none'],
  ['aws without profile, rule on', bash('aws s3 ls', AWS), 'deny'],
  ['aws with profile, rule on', bash('aws s3 ls --profile dev', AWS), 'none'],
  // Ask.
  ['git commit', bash('git commit -m x'), 'ask'],
  ['git push', bash('git push origin main'), 'ask'],
  ['rm -rf', bash('rm -rf build'), 'ask'],
  ['cat .env', bash('cat .env'), 'ask'],
  ['print a live credential', bash('aws ecr get-login-password --profile dev'), 'ask'],
  ['MCP write', run(ON, 'mcp__grafana__update_dashboard', {}), 'ask'],
  ['subagent brief mentioning kubeconfig', run(ON, 'Agent', { prompt: 'read the kubeconfig docs' }), 'none'],
];

let failed = 0;
for (const [name, got, want] of cases) {
  if (got !== want) { failed++; console.log(`FAIL  ${name}: got ${got}, want ${want}`); }
}
console.log(`${cases.length - failed}/${cases.length} passed`);
fs.rmSync(dir, { recursive: true, force: true });
process.exit(failed ? 1 : 0);
