#!/usr/bin/env bash
# Sovereign Store — Local Structural Smoke Test
# Pre-PR local check for metadata files. Full schema validation runs in CI.
#
# Performance note: each file is parsed by ONE awk process. The previous
# implementation spawned several grep/sed/echo subprocesses per field, which is
# extremely slow on Windows (Git Bash) where process creation is expensive.

set -euo pipefail

echo "🚀 Starting Sovereign Store Structural Smoke Test..."

FOUND_ERRORS=0

# awk program: validates one YAML file. Prints error lines; exits 1 on any error.
# Variables: open_source (0/1)
read -r -d '' AWK_PROG <<'AWK_EOF' || true
function trim(s) { sub(/^[[:space:]]+/, "", s); sub(/[[:space:]]+$/, "", s); return s }

# Strip surrounding quotes, or a trailing "# comment" for unquoted values
function unquote(v,   q, i) {
    v = trim(v)
    q = substr(v, 1, 1)
    if (q == "\"" || q == "'") {
        i = index(substr(v, 2), q)
        return (i > 0) ? substr(v, 2, i - 1) : substr(v, 2)
    }
    sub(/[[:space:]]+#.*$/, "", v)
    if (v ~ /^#/) v = ""
    return trim(v)
}

function has(k) { return (k in first) }

# Raw text after "key:" on the first line where the key appears
function raw(k,   l) {
    l = lines[first[k]]
    sub("^[[:space:]]*" k ":", "", l)
    return trim(l)
}

# Key present but empty: '', "", null, ~, or blank with no deeper-indented child block
function is_empty(k,   r, i, ind, nxt, nind) {
    r = raw(k)
    if (r ~ /^(""|''|null|~)([[:space:]]+#.*)?$/) return 1
    if (unquote(r) != "") return 0
    i = first[k]
    ind = lines[i];   match(ind, /^[[:space:]]*/); ind = substr(ind, 1, RLENGTH)
    nxt = lines[i+1]; match(nxt, /^[[:space:]]*/); nind = RLENGTH
    return !(nind > length(ind) && substr(nxt, 1, length(ind)) == ind)
}

function check_enum(k, allowed,   v) {
    if (!has(k)) return
    v = unquote(raw(k))
    if (v == "") return
    if (v !~ ("^(" allowed ")$")) {
        gsub(/\|/, " ", allowed)
        print "  ❌ invalid enum value for '" k "': \"" v "\" — allowed: " allowed
        err = 1
    }
}

function check_pattern(k, re, msg,   v) {
    if (!has(k)) return
    v = unquote(raw(k))
    if (v != "" && v !~ re) {
        print "  ❌ invalid " k ": '" v "' " msg
        err = 1
    }
}

{
    sub(/\r$/, "")
    lines[NR] = $0
    if (match($0, /^[[:space:]]*[A-Za-z0-9_]+:/)) {
        k = substr($0, 1, RLENGTH - 1)
        sub(/^[[:space:]]+/, "", k)
        if (!(k in first)) first[k] = NR
    }
}

END {
    err = 0
    if (!has("kind")) { print "  ❌ missing required field: kind"; exit 1 }
    kind = unquote(raw("kind")); gsub(/[[:space:]]/, "", kind)

    if      (kind == "CompanyProfile")           fields = "apiVersion kind slug displayName corporateHQ website"
    else if (kind == "SoftwareListing")          fields = "apiVersion kind companyRef vendor product version shortDescription fullDescription sovereignCoreRelevance category industries intendedUsers availabilityState lifecycleStatus storefrontVisibility hq format airgapReady podSecurityStandard type repository"
    else if (kind == "HardwareProfile")          fields = "apiVersion kind companyRef vendor product shortDescription fullDescription sovereignCoreRelevance category industries intendedUsers availabilityState lifecycleStatus storefrontVisibility hq capabilities"
    else if (kind == "ModelListing")             fields = "apiVersion kind companyRef vendor product version shortDescription fullDescription sovereignCoreRelevance category industries intendedUsers availabilityState lifecycleStatus storefrontVisibility enabled license hq format weightsRepository servingEngine"
    else if (kind == "ServiceProfile")           fields = "apiVersion kind companyRef name shortDescription fullDescription sovereignCoreRelevance industries intendedUsers availabilityState lifecycleStatus storefrontVisibility serviceType hq"
    else if (kind == "SovereignCoreHelmMapping") fields = "apiVersion kind"
    else { print "  ⚠️ unknown kind: " kind; exit 1 }

    n = split(fields, flist, " ")
    for (j = 1; j <= n; j++) {
        f = flist[j]
        # Open-source community listings do not declare a vendor HQ
        if (open_source && f == "hq") continue
        if (!has(f)) {
            print "  ❌ missing required field: " f; err = 1
        } else if (f != "capabilities" && is_empty(f)) {
            print "  ❌ required field present but empty: " f; err = 1
        }
    }

    # Enum checks — mirror the constraints in the JSON schemas.
    hq_enum = "USA|UK|France|Germany|India|Canada|Australia|Japan|Finland|Belgium"
    if (kind == "ModelListing" || kind == "SoftwareListing" || kind == "HardwareProfile" || kind == "ServiceProfile") {
        check_enum("hq", hq_enum)
        check_enum("ultimateParentCompanyHQ", hq_enum)
    } else if (kind == "CompanyProfile") {
        check_enum("corporateHQ", hq_enum "|Global")
        check_enum("ultimateParentCompanyHQ", hq_enum "|Global")
    }

    # Field pattern / naming convention checks
    if (has("apiVersion") && unquote(raw("apiVersion")) != "" && unquote(raw("apiVersion")) != "sovereign-catalog.io/v1alpha1") {
        print "  ❌ invalid apiVersion format: '" unquote(raw("apiVersion")) "' (expected: sovereign-catalog.io/v1alpha1)"; err = 1
    }
    check_pattern("slug", "^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]$", "(expected: lowercase alphanumeric and hyphens, e.g. 'nova-shield-tech')")
    check_pattern("companyRef", "^companies/([a-z0-9][a-z0-9-]*[a-z0-9]|[a-z0-9])$", "(expected: 'companies/<slug>')")
    check_pattern("lifecycleStatus", "^(draft|review|approved|deprecated|retired)$", "(expected: draft|review|approved|deprecated|retired)")
    check_pattern("storefrontVisibility", "^(public|unlisted|private)$", "(expected: public|unlisted|private)")
    check_pattern("availabilityState", "^(available_central_it|byop_ready|technical_assets_available|discoverable_only)$", "(expected: available_central_it|byop_ready|technical_assets_available|discoverable_only)")

    exit err
}
AWK_EOF

# Locate all metadata & profile YAML files in components and companies
while IFS= read -r meta_file; do
    [ -z "$meta_file" ] && continue
    echo "🔍 Checking file: $meta_file"

    open_source=0
    case "$meta_file" in
        */open-source/*) open_source=1 ;;
    esac

    if ! awk -v open_source="$open_source" "$AWK_PROG" "$meta_file"; then
        FOUND_ERRORS=1
    fi
done < <(find components companies \( -name "profile.yaml" -o \( -name "metadata.yaml" -not -path "*/open-source/*" \) -o -path "*/open-source/*/v*/metadata.yaml" \) -print 2>/dev/null)

# Open-source products imported into the platform (metadata.yaml with a spec.catalog block) need schema.json next to it
while IFS= read -r meta_file; do
    [ -z "$meta_file" ] && continue
    if grep -Eq '^[[:space:]]{2}catalog:' "$meta_file"; then
        schema_file="$(dirname "$meta_file")/schema.json"
        if [ ! -s "$schema_file" ]; then
            echo "❌ $meta_file has spec.catalog but $schema_file is missing or empty"
            FOUND_ERRORS=1
        fi
    fi
done < <(find components/software/open-source -name "metadata.yaml" -print 2>/dev/null)

if [ "$FOUND_ERRORS" -eq 1 ]; then
    echo "❌ Validation FAILED. Please resolve missing attributes."
    exit 1
fi

echo "✅ Validation PASSED. Ready for PR."
exit 0
