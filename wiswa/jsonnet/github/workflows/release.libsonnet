local utils = import 'utils.libsonnet';

function(settings)
  local has_qa_workflow = settings.project_type == 'python' ||
                          settings.project_type == 'typescript';
  local optional_workflows = std.set(
    ['Prettier', 'Spelling', 'markdownlint'] +
    (if has_qa_workflow then ['QA'] else []) +
    (if settings.want_tests then ['Tests'] else [])
  );
  local required_workflows = std.set(
    (if !settings.private then ['Publish'] else []) +
    (if settings.want_appimage then ['AppImage'] else []) +
    (if utils.wantFlatpakOutputs(settings) then ['Flatpak'] else []) +
    (if settings.want_pyinstaller then ['PyInstaller'] else []) +
    (if settings.want_snap then ['Snap'] else []) +
    settings.github.workflows.release_gate_workflows
  );
  local watched_workflows = std.set(required_workflows + optional_workflows);
  {
    concurrency: utils.publishConcurrency(
      '${{ github.workflow }}-${{ github.event.workflow_run.head_sha }}'
    ),
    jobs: {
      'publish-release': {
        [if settings.github.workflows.release_environment != '' then 'environment']:
          settings.github.workflows.release_environment,
        name: 'Publish Release',
        permissions: {
          actions: 'write',
          contents: 'write',
        },
        'runs-on': 'ubuntu-latest',
        steps: [
          utils.checkout(),
          {
            id: 'guard',
            name: 'Check trigger conditions',
            env: {
              GH_TOKEN: '${{ github.token }}',
              HEAD_SHA: '${{ github.event.workflow_run.head_sha }}',
              REPO: '${{ github.repository }}',
              TRIGGER_CONCLUSION: '${{ github.event.workflow_run.conclusion }}',
            },
            run: |||
              if [[ "$TRIGGER_CONCLUSION" != 'success' ]]; then
                echo "Triggering workflow concluded with '${TRIGGER_CONCLUSION}', nothing to do."
                echo 'proceed=false' >> "$GITHUB_OUTPUT"
                exit 0
              fi
              tag=''
              while IFS=$'\t' read -r ref obj_type obj_sha; do
                [[ -z "$ref" ]] && continue
                if [[ "$obj_type" == 'commit' ]]; then
                  target_sha="$obj_sha"
                else
                  target_sha=$(gh api "repos/${REPO}/git/tags/${obj_sha}" \
                    --jq '.object.sha' 2>/dev/null || echo '')
                fi
                if [[ "$target_sha" == "$HEAD_SHA" ]]; then
                  tag="${ref#refs/tags/}"
                  break
                fi
              done < <(gh api "repos/${REPO}/git/matching-refs/tags/v" \
                --jq '.[] | [.ref, .object.type, .object.sha] | @tsv')
              if [[ -z "$tag" ]]; then
                echo "No v* tag points at ${HEAD_SHA}, nothing to do."
                echo 'proceed=false' >> "$GITHUB_OUTPUT"
                exit 0
              fi
              echo "Found release tag ${tag} for SHA ${HEAD_SHA}."
              echo "tag=${tag}" >> "$GITHUB_OUTPUT"
              echo 'proceed=true' >> "$GITHUB_OUTPUT"
            |||,
          },
          {
            id: 'check',
            'if': "steps.guard.outputs.proceed == 'true'",
            name: 'Check all required workflows succeeded',
            env: {
              GH_TOKEN: '${{ github.token }}',
              HEAD_SHA: '${{ github.event.workflow_run.head_sha }}',
              TAG: '${{ steps.guard.outputs.tag }}',
            },
            run: |||
              tag="$TAG"
              sha="$HEAD_SHA"
              required_workflows=(%(required)s)
              optional_workflows=(%(optional)s)
              all_success=true
              process_workflow() {
                local workflow="$1" treat_missing="$2"
                local run status conclusion
                # A tag push and a branch push of the same commit each start a run. Prefer the run
                # for the tag, then any run for the commit.
                run=$(gh run list --workflow "$workflow" --commit "$sha" --json headBranch,status,conclusion |
                  jq -c --arg tag "$tag" '(map(select(.headBranch == $tag)) + .)[0]') || run=''
                if [[ -z "$run" || "$run" == 'null' ]]; then
                  if [[ "$treat_missing" == 'pending' ]]; then
                    echo "Required workflow '$workflow' has not registered a run yet."
                    return 2
                  fi
                  echo "Optional workflow '$workflow' did not run for this commit; skipping."
                  return 0
                fi
                status=$(echo "$run" | jq -r '.status') || status=''
                conclusion=$(echo "$run" | jq -r '.conclusion') || conclusion=''
                case "$conclusion" in
                  failure|cancelled|timed_out|startup_failure|action_required)
                    echo "::error::Workflow '$workflow' ${conclusion}."
                    return 1
                    ;;
                  success|skipped|neutral)
                    return 0
                    ;;
                  *)
                    if [[ "$status" == 'completed' ]]; then
                      echo "::error::Workflow '$workflow' completed with unexpected conclusion '${conclusion}'."
                      return 1
                    fi
                    echo "Workflow '$workflow' still pending (status=${status})."
                    return 2
                    ;;
                esac
              }
              for workflow in "${required_workflows[@]}"; do
                rc=0
                process_workflow "$workflow" pending || rc=$?
                [[ $rc -eq 1 ]] && exit 1
                [[ $rc -eq 2 ]] && all_success=false
              done
              for workflow in "${optional_workflows[@]}"; do
                rc=0
                process_workflow "$workflow" skip || rc=$?
                [[ $rc -eq 1 ]] && exit 1
                [[ $rc -eq 2 ]] && all_success=false
              done
              if [[ "$all_success" != 'true' ]]; then
                echo 'Not all required workflows have completed yet.'
                exit 0
              fi
              echo "All required workflows succeeded for ${tag}."
              echo "ready=true" >> "$GITHUB_OUTPUT"
            ||| % {
              required: std.join(' ', ["'" + w + "'" for w in required_workflows]),
              optional: std.join(' ', ["'" + w + "'" for w in optional_workflows]),
            },
          },
          {
            'if': "steps.check.outputs.ready == 'true'",
            name: 'Publish release',
            env: {
              GH_TOKEN: '${{ github.token }}',
              TAG: '${{ steps.guard.outputs.tag }}',
            },
            run: 'gh release edit "$TAG" --draft=false',
          },
          {
            'if': 'always()',
            name: 'Delete prior non-publishing Release runs',
            env: {
              GH_TOKEN: '${{ github.token }}',
              REPO: '${{ github.repository }}',
              RUN_ID: '${{ github.run_id }}',
            },
            run: |||
              delete_run() {
                local id="$1" reason="$2"
                echo "Deleting prior Release run ${id} (${reason})."
                gh run delete --repo "$REPO" "$id" || true
              }
              published_step_skipped() {
                local id="$1"
                local step_conclusion
                step_conclusion=$(gh api "repos/${REPO}/actions/runs/${id}/jobs" \
                  --jq '[.jobs[].steps[] | select(.name == "Publish release")][0].conclusion' 2>/dev/null || echo '')
                [[ "$step_conclusion" == 'skipped' ]]
              }
              gh run list --repo "$REPO" --workflow 'Release' \
                --json databaseId,status,conclusion --limit 100 \
                | jq -r --arg self "$RUN_ID" \
                    '.[] | select((.databaseId|tostring) != $self) | select(.status == "completed") | [.databaseId, .conclusion] | @tsv' \
                | while IFS=$'\t' read -r id conclusion; do
                    [[ -z "$id" ]] && continue
                    case "$conclusion" in
                      skipped|cancelled|neutral)
                        delete_run "$id" "$conclusion"
                        ;;
                      success)
                        if published_step_skipped "$id"; then
                          delete_run "$id" 'success without publish'
                        fi
                        ;;
                    esac
                  done
            |||,
          },
          {
            'if': "steps.guard.outputs.proceed != 'true' || steps.check.outputs.ready != 'true'",
            name: 'Cancel this run so it can be cleaned up',
            env: {
              GH_TOKEN: '${{ github.token }}',
              REPO: '${{ github.repository }}',
              RUN_ID: '${{ github.run_id }}',
            },
            run: |||
              echo 'This run did not publish; cancelling so a later run can remove it.'
              gh run cancel --repo "$REPO" "$RUN_ID" || true
              sleep 30
            |||,
          },
        ],
      },
    },
    name: 'Release',
    on: {
      workflow_run: {
        types: ['completed'],
        workflows: watched_workflows,
      },
    },
    permissions: {},
  }
