const { exec } = require("child_process");
const fs = require("fs");
const path = require("path");

const projectDir = __dirname;
const branch = "main"; // change if your default branch is master or another name
let timer = null;
let isRunning = false;

function syncToGitHub() {
  if (isRunning) return;
  isRunning = true;

  const timestamp = new Date().toISOString();
  const cmd = `git add -A && git diff --cached --quiet || (git commit -m "auto: sync ${timestamp}" && git push origin ${branch})`;

  exec(cmd, { cwd: projectDir }, (err, stdout, stderr) => {
    isRunning = false;
    if (err) {
      console.error("[auto-push] Error:", stderr || err.message);
      return;
    }
    if (stdout.trim()) {
      console.log("[auto-push] Pushed changes:", stdout.trim());
    }
  });
}

fs.watch(projectDir, { recursive: true }, (eventType, filename) => {
  if (!filename) return;
  if (
    filename.startsWith(".git") ||
    filename.startsWith("node_modules") ||
    filename === "auto-push.js"
  ) {
    return;
  }
  clearTimeout(timer);
  timer = setTimeout(syncToGitHub, 2500);
});

console.log(`[auto-push] Watching ${projectDir} on branch "${branch}"...`);