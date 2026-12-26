import {join} from "node:path";
const candidates = [
  process.env.NL2DLTL_PYTHON,
  join(".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python"),
  process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA,"Programs/Python/Python311/python.exe"),
  "python3", "python"
];
for (const path of candidates.filter(Boolean)) {
  const exe = Bun.which(path);
  if (!exe || !Bun.spawnSync([exe,"-c","import yaml, openai, hierarchy.pipeline"], {stderr:"ignore"}).success) continue;
  const server = Bun.spawn([exe, "-u", "-m", "gui.server"], {stdout:"inherit",stderr:"inherit"});
  process.on("SIGINT",()=>server.kill());
  process.exit(await server.exited);
}
console.error("请用 Python 3.11 安装 requirements.txt，并设置 NL2DLTL_PYTHON 为解释器路径。");
process.exit(1);
