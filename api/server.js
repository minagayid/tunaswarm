/* Optional Node compatibility entrypoint.
 *
 * The canonical server is the dependency-free Python implementation. This
 * wrapper exists only for users who already launch local tools through Node;
 * it does not implement a second database or API stack.
 */
const path = require('path')
const { spawnSync } = require('child_process')

const root = path.resolve(__dirname, '..')
const python = process.env.TUNASWARM_PYTHON || (process.platform === 'win32' ? 'py' : 'python3')
const result = spawnSync(python, ['-m', 'api.server'], {
  cwd: root,
  stdio: 'inherit',
  shell: false,
})

if (result.error) {
  console.error(`Could not start Python API: ${result.error.message}`)
  process.exit(1)
}
process.exit(result.status ?? 1)
