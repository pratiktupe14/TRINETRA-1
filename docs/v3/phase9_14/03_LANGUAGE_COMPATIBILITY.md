# Language Compatibility

| Language | Manifests | Lockfiles | Parser | Runtime Execution |
| --- | --- | --- | --- | --- |
| `python` | `requirements.txt, pyproject.toml` | `poetry.lock` | `SUPPORTED` | `DISPOSABLE_FIXTURE_ONLY` |
| `javascript` | `package.json` | `package-lock.json, yarn.lock, pnpm-lock.yaml` | `SUPPORTED` | `METADATA_ONLY_OR_FIXTURE` |
| `typescript` | `package.json, tsconfig.json` | `package-lock.json, pnpm-lock.yaml` | `SUPPORTED` | `METADATA_ONLY` |
| `java` | `pom.xml, build.gradle` | `gradle.lockfile` | `SUPPORTED_READ_ONLY` | `COMPILER_UNCONFIGURED` |
| `c` | `CMakeLists.txt` | `conan.lock` | `SUPPORTED_READ_ONLY` | `COMPILER_UNCONFIGURED` |
| `cpp` | `CMakeLists.txt, vcpkg.json` | `conan.lock` | `SUPPORTED_READ_ONLY` | `COMPILER_UNCONFIGURED` |
