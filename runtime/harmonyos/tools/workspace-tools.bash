# Sourced by non-interactive Bash inside the managed workspace.
[[ ${HARMONY_PROOT_MANAGED_SHELL-} == 1 ]] || return 0

if ! command -v pnpm >/dev/null && [[ -r /pnpm-harmony-v2/bin/pnpm.mjs ]]; then
    pnpm() {
        if type -P pnpm >/dev/null; then
            command pnpm "$@"
            return
        fi
        local -x pnpm_config_pm_on_fail=${pnpm_config_pm_on_fail-${PNPM_CONFIG_PM_ON_FAIL-warn}}
        local -x pnpm_config_runtime_on_fail=${pnpm_config_runtime_on_fail-${PNPM_CONFIG_RUNTIME_ON_FAIL-error}}
        local remaining=("$@")
        while (("${#remaining[@]}")); do
            case ${remaining[0]} in
                -C|--dir|--filter|--filter-prod)
                    (("${#remaining[@]}" > 1)) || break
                    remaining=("${remaining[@]:2}")
                    ;;
                --dir=*|--filter=*|--filter-prod=*|-r|--recursive|-w|--workspace-root)
                    remaining=("${remaining[@]:1}")
                    ;;
                install|i|add|update|up|upgrade|remove|rm|uninstall|un)
                    local -x pnpm_config_node_linker=${pnpm_config_node_linker-${PNPM_CONFIG_NODE_LINKER-hoisted}}
                    local -x pnpm_config_package_import_method=${pnpm_config_package_import_method-${PNPM_CONFIG_PACKAGE_IMPORT_METHOD-copy}}
                    local -x pnpm_config_prefer_symlinked_executables=${pnpm_config_prefer_symlinked_executables-${PNPM_CONFIG_PREFER_SYMLINKED_EXECUTABLES-false}}
                    local -x pnpm_config_ignore_scripts=${pnpm_config_ignore_scripts-${PNPM_CONFIG_IGNORE_SCRIPTS-true}}
                    break
                    ;;
                *) break ;;
            esac
        done
        /bin/node /pnpm-harmony-v2/bin/pnpm.mjs "$@"
    }
fi

if ! command -v tsc >/dev/null; then
    tsc() {
        if type -P tsc >/dev/null; then
            command tsc "$@"
            return
        fi
        if [[ -f ./node_modules/typescript/bin/tsc ]]; then
            /bin/node ./node_modules/typescript/bin/tsc "$@"
            return
        fi

        local carrier=/.dsh-0.3.0-rc.1
        local manifest=$carrier/dsh/node_modules/@mobile-harness/lsp/workspace-tsc.sha256
        local compiler
        if [[ -r $manifest ]] && compiler=$(
            {
                IFS= read -r entry &&
                    [[ $entry =~ ^lsp-[0-9a-f]{20}/node_modules/typescript/bin/tsc$ ]] &&
                    cd "$carrier/toolchains" &&
                    /bin/busybox sha256sum -c - >/dev/null &&
                    printf '%s\n' "$entry"
            } < "$manifest" 2>/dev/null
        ); then
            /bin/node "$carrier/toolchains/$compiler" "$@"
            return
        fi
        printf '%s\n' 'tsc: Run from a project root with its TypeScript dependency installed, or enable Mobile Harness LSP to install the bundled toolchain.' >&2
        return 127
    }
fi
