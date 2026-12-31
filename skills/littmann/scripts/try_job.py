#!/usr/bin/env python3
# A part of the skill of Littmann, littmann.dev/docs/agents. A scan passes it, since it uses nothing of the app that it is for.
"""try_job.py WORKFLOW [--merge BRANCH] [NAME=VALUE ...]

Runs the jobs of a workflow for GitHub on this Mac, every `run:` as it stands in the file, before anybody pushes it:

  try_job.py .github/workflows/dead-code.yml --merge my-branch
  try_job.py .github/workflows/remove-dead-code.yml FOLDER=App/Old/

With --merge, a job gets what GitHub would check out for a pull request: my-branch, merged into the branch that is checked out here. Without, it gets
that branch as it was committed. NAME=VALUE sets a variable of every job.

A job runs after those that it needs, in a clone of its own, and gets nothing from them but their outputs and artifacts. All of them run on this Mac,
whatever `runs-on` says. Nothing changes here, and nothing goes online but for what the steps fetch themselves: `brew` does nothing, `git push` goes into
another clone, and `gh` writes the pull request down and opens none. It refuses what the `permissions` of the job do not allow. `littmann` is the one of
this Mac, or that of $LITTMANN, and SKILL is the folder of this skill. Of the actions (`uses:`), upload-artifact and download-artifact carry files from job
to job, and all others are left out.

It prints for each job what its steps say and its summary, then the pull request, and ends with 1 when a job failed.
"""
import collections
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))

GH = '''#!/bin/bash
# The calls of the jobs. Every pull request is a file, also one from a fork, which can have a branch of the same name. A token is the list of what it may do.
[ -n "$GH_TOKEN" ] || { echo "gh: there is no token" >&2; exit 4; }
may() { case " $GH_TOKEN " in *" $1:$2 "* | *" $1:write "*) ;; *) echo "gh: the token of this job lacks the permission $1: $2" >&2; exit 1 ;; esac; }
call="$1 $2"
while [ $# -gt 0 ]; do case $1 in --base) base=$2; shift ;; --head) head=$2; shift ;; --title) title=$2; shift ;; --body-file) body=$2; shift ;; --jq) jq=$2; shift ;; esac; shift; done
case "$call" in
  "pr list") may pull-requests read; cat "$STANDIN"/pull*.json 2> /dev/null | jq -s --arg head "$head" 'map(select(.head == $head))' | jq "$jq" ;;
  "pr create")
    # The branch was pushed with the same token.
    may contents write; may pull-requests write
    git -C "$STANDIN/remote.git" rev-parse --verify --quiet "refs/heads/$head" > /dev/null || { echo "gh: no such branch" >&2; exit 1; }
    /usr/bin/python3 -c 'import json, sys; json.dump(dict(head=sys.argv[1], base=sys.argv[2], title=sys.argv[3], body=open(sys.argv[4]).read(), token=sys.argv[5], isCrossRepository=False), open(sys.argv[6], "w"))' \\
      "$head" "$base" "$title" "$body" "$GH_TOKEN" "$STANDIN/pull.json" ;;
  "auth git-credential") ;;
  *) echo "gh: this stand-in does not know: $call" >&2; exit 1 ;;
esac
'''


def run(*args, **more):
    return subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **more)


def git(folder, *args):
    # GitHub does not know either what somebody here has told git about hooks, line ends and colors. And a hook that starts this has the names of its own repository in the environment, which
    # count more than `folder`.
    env = dict({k: v for k, v in os.environ.items() if not k.startswith('GIT_')}, GIT_CONFIG_GLOBAL='/dev/null')
    r = run('git', '-C', folder, '-c', 'user.name=Somebody', '-c', 'user.email=somebody@example.org', '-c', 'commit.gpgsign=false', '-c', 'init.defaultBranch=main', *args, env=env)
    if r.returncode:
        sys.exit('git %s: %s' % (' '.join(args), r.stdout.decode('utf-8', 'replace').strip()))
    return r.stdout.decode('utf-8', 'replace').strip()


def on_one_line(text):
    """A path, a name from the file or a message of Ruby, for a message."""
    return re.sub(r'[\x00-\x1f\x7f-\x9f\u2028\u2029]+', ' ', text)


def as_text(value):
    """What the file has where a text belongs. YAML makes `false` and `5` out of these two, and nothing out of an empty place. A list is no text."""
    return value if isinstance(value, str) else '' if value is None or isinstance(value, (dict, list)) else json.dumps(value)


def workflow_in(text):
    """A workflow as its file has it. macOS has a reader of YAML in Ruby, and none in Python."""
    # Options for a newer Ruby, in RUBYOPT, would end this one. No file may make objects of Ruby but these, which are ways to write a text.
    read = 'puts JSON.dump(YAML.safe_load(STDIN.read, permitted_classes: [Date, Symbol, Time], aliases: true))'
    r = subprocess.run(['/usr/bin/ruby', '--disable=rubyopt', '-rdate', '-ryaml', '-rjson', '-e', read], input=text.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        # Ruby says first where in its own library it noticed that.
        said = (r.stderr.decode('utf-8', 'replace').strip().splitlines() or ['Ruby cannot read it'])[0]
        sys.exit('this is no workflow: %s' % on_one_line(re.sub(r"^\S+:\d+:in .*?': (\(<unknown>\): )?| \([\w:]+\)$", '', said)))
    workflow = json.loads(r.stdout)
    jobs = workflow.get('jobs') if isinstance(workflow, dict) else None
    if not jobs or not isinstance(jobs, dict):
        sys.exit('this is no workflow: it has no jobs')
    for name, job in jobs.items():
        if not isinstance(job, dict):
            sys.exit('this is no workflow: the job %s has no steps' % on_one_line(name))
    return workflow


def steps_of(name, job):
    """The steps of a job whose turn has come. One that is skipped may be of a kind that this runner cannot do."""
    if job.get('uses'):
        sys.exit('the job %s calls another workflow, and this runner cannot do that' % on_one_line(name))
    steps = job.get('steps')
    if not steps or not isinstance(steps, list):
        sys.exit('this is no workflow: the job %s has no steps' % on_one_line(name))
    return [s if isinstance(s, dict) else {} for s in steps]


def needs_of(job):
    needs = job.get('needs')
    return [] if needs is None else [as_text(n) for n in (needs if isinstance(needs, list) else [needs])]


def token_for(rights):
    """The token of a job with these `permissions`. When nobody says any, GitHub gives what the settings of the repository say, and in a new one that is to read."""
    if rights is None or isinstance(rights, str):
        rights = dict.fromkeys(['contents'] if rights is None else ['contents', 'pull-requests'], 'write' if rights == 'write-all' else 'read')
    return ' '.join(['token'] + ['%s:%s' % x for x in rights.items()])


def lines_in(path):
    with open(path) as f:
        return [line for line in f.read().splitlines() if line]


def pairs_in(path):
    """What a step has written into the file for its outputs, or into that for variables."""
    return dict(line.split('=', 1) for line in lines_in(path) if '=' in line)


# What a job came to. Without a code, it was skipped.
Ran = collections.namedtuple('Ran', 'name code said summary steps')


class Runner:
    """What GitHub does with the jobs of a workflow, as far as those of this skill need it."""

    def __init__(self, place, littmann, source, **secrets):
        """All that it makes lies in the folder `place`. The jobs push to a clone of the repository `source`."""
        self.place, self.bin, self.temp, self.artifacts, self.remote = place, *(os.path.join(place, n) for n in ('bin', 'temp', 'artifacts', 'remote.git'))
        self.secrets, self.done, self.outputs, self.token = secrets, {}, {}, ''
        git(place, 'clone', '-q', '--bare', source, self.remote)
        os.makedirs(self.bin)
        os.symlink(littmann, os.path.join(self.bin, 'littmann'))
        for name, text in (('gh', GH), ('brew', '#!/bin/sh\nexit 0\n')):
            path = os.path.join(self.bin, name)
            with open(path, 'w') as f:
                f.write(text)
            os.chmod(path, 0o755)

    def clone(self, commit):
        """A checkout for one job alone."""
        folder = tempfile.mkdtemp(prefix='work-', dir=self.place)
        # What --merge has made is on no branch.
        git(self.place, 'clone', '-q', '-c', 'remote.origin.fetch=+refs/pull/*:refs/remotes/pull/*', self.remote, folder)
        git(folder, 'checkout', '-q', '--detach', commit)
        return folder

    def value(self, text):
        """`${{ secrets.TOKEN || github.token }}` in `text`, from what this runner knows. Anything else is empty, as it is at GitHub."""
        known = {'github.token': self.token, 'runner.temp': self.temp}
        known.update({'secrets.%s' % k: v for k, v in self.secrets.items()})
        known.update({'steps.%s.outputs.%s' % (s, k): v for s, all_of in self.outputs.items() for k, v in all_of.items()})
        known.update({'needs.%s.outputs.%s' % (j, k): v for j, all_of in self.done.items() for k, v in all_of['outputs'].items()})
        return re.sub(r'\$\{\{\s*(.*?)\s*\}\}', lambda m: next((known[x.strip()] for x in m.group(1).split('||') if known.get(x.strip())), ''), '' if text is None else str(text))

    def is_wanted(self, said, is_well):
        """Whether a step or a job with `if: said` runs, after everything before it went well or not."""
        if said is None or said == 'success()':
            return is_well
        if said in ('failure()', 'always()'):
            return said == 'always()' or not is_well
        m = re.match(r"^([\w.-]+)\s*(==|!=)\s*'([^']*)'$", str(said))
        if not m:
            sys.exit('this runner does not understand `if: %s`' % on_one_line(as_text(said)))
        return is_well and (self.value('${{ %s }}' % m.group(1)) == m.group(3)) == (m.group(2) == '==')

    def carry(self, step, folder):
        """Puts files into an artifact, or gets them out of one, as two actions do. Answers why it could not."""
        said = {k: self.value(v) for k, v in (step.get('with') or {}).items()}
        name, path = said.get('name', 'artifact'), said.get('path', '')
        box = os.path.join(self.artifacts, name)
        if step['uses'].startswith('actions/download-artifact'):
            if not os.path.isdir(box):
                return 'There is no artifact with the name %s\n' % name
            shutil.copytree(box, os.path.join(folder, path), dirs_exist_ok=True)
            return ''
        found = [f for line in path.splitlines() for f in glob.glob(os.path.join(folder, line.strip()))]
        # Of the way to them, an artifact keeps only what not all of them share. A folder by itself gives what is in it.
        top = os.path.commonpath(found) if found else ''
        top = top if os.path.isdir(top) else os.path.dirname(top)
        for f in found:
            to = os.path.normpath(os.path.join(box, os.path.relpath(f, top)))
            if os.path.isdir(f):
                shutil.copytree(f, to, dirs_exist_ok=True)
            else:
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copyfile(f, to)
        return ''

    def work(self, workflow, name, folder, **more):
        """Runs the steps of the job `name` in `folder`. Answers the exit code, what they said, the summary, and which steps ran."""
        job = workflow['jobs'][name]
        self.token = token_for(job.get('permissions', workflow.get('permissions')))
        shutil.rmtree(self.temp, ignore_errors=True)
        os.makedirs(self.temp)
        self.outputs, code, said, summary, ran = {}, 0, '', '', []
        # What a step can leave for those after it: variables, and folders on the PATH.
        given, paths = {}, [self.bin, os.environ['PATH']]
        for n, step in enumerate(steps_of(name, job)):
            uses, script = as_text(step.get('uses')), as_text(step.get('run'))
            carries = re.match(r'actions/(up|down)load-artifact@', uses)
            if uses and not script and not carries or not self.is_wanted(step.get('if'), code == 0):
                continue
            if not carries and not script.strip():
                sys.exit('this is no workflow: a step of the job %s has no text behind `run` or `uses`' % on_one_line(name))
            ran.append(as_text(step.get('name')) or uses or script.strip().splitlines()[0])
            if carries:
                why = self.carry(step, folder)
                code, said = code or (1 if why else 0), said + why
                continue
            files = {k: os.path.join(self.temp, '_%s_%d' % (k, n)) for k in ('GITHUB_OUTPUT', 'GITHUB_STEP_SUMMARY', 'GITHUB_ENV', 'GITHUB_PATH')}
            for f in files.values():
                open(f, 'w').close()
            env = {k: os.environ[k] for k in ('HOME', 'USER', 'TMPDIR', 'DEVELOPER_DIR') if k in os.environ}
            env.update(files, PATH=':'.join(paths), GITHUB_WORKSPACE=folder, RUNNER_TEMP=self.temp, STANDIN=self.place, GIT_CONFIG_GLOBAL='/dev/null')
            for level in (workflow.get('env'), job.get('env'), given, step.get('env')):
                env.update({k: self.value(v) for k, v in (level or {}).items()})
            env.update(more)
            r = run('/bin/bash', '-e', '-c', script, cwd=os.path.join(folder, self.value(step.get('working-directory'))), env=env)
            # GitHub goes on to the steps for a failure, and the job has failed whatever these do.
            code = code or r.returncode
            said += r.stdout.decode('utf-8', 'replace')
            self.outputs[step.get('id', '')] = pairs_in(files['GITHUB_OUTPUT'])
            with open(files['GITHUB_STEP_SUMMARY']) as f:
                summary += f.read()
            given.update(pairs_in(files['GITHUB_ENV']))
            paths = lines_in(files['GITHUB_PATH'])[::-1] + paths
        self.done[name] = {'is_well': code == 0, 'outputs': {k: self.value(v) for k, v in (job.get('outputs') or {}).items()}}
        return code, said, summary, ran

    def run_all(self, workflow, commit, **more):
        """Runs every job after those that it needs, in a clone of its own at `commit`. Answers what each came to, in that order."""
        jobs, out, self.done = workflow['jobs'], [], {}
        shutil.rmtree(self.artifacts, ignore_errors=True)
        while len(out) < len(jobs):
            name = next((n for n in jobs if n not in self.done and all(x in self.done for x in needs_of(jobs[n]))), None)
            if name is None:
                sys.exit('some of these jobs wait for each other, or for one that is not there: %s' % on_one_line(', '.join(n for n in jobs if n not in self.done)))
            title = as_text(jobs[name].get('name')) or name
            if self.is_wanted(jobs[name].get('if'), all(self.done[x]['is_well'] for x in needs_of(jobs[name]))):
                out.append(Ran(title, *self.work(workflow, name, self.clone(commit), **more)))
            else:
                self.done[name] = {'is_well': False, 'outputs': {}}
                out.append(Ran(title, None, '', '', []))
        return out


def main(argv):
    if not argv or '-h' in argv or '--help' in argv:
        print(__doc__.strip())
        return 0 if argv else 2
    branch, values, path, i = None, {}, None, 0
    while i < len(argv):
        a = argv[i]
        if a == '--merge' or a.startswith('--merge='):
            branch, i = (a[len('--merge='):], i) if '=' in a else (argv[i + 1] if i + 1 < len(argv) else '', i + 1)
        elif re.match(r'[A-Z_][A-Z0-9_]*=', a):
            values.update([a.split('=', 1)])
        elif path is None and not a.startswith('-'):
            path = a
        else:
            sys.exit('what is %s? try_job.py --help says how to use this' % a)
        i += 1
    if path is None or branch == '':
        sys.exit('name the file of a workflow%s' % ('' if path is None else ', and a branch after --merge'))
    littmann = shutil.which(os.environ.get('LITTMANN') or 'littmann')
    if not littmann:
        sys.exit('there is no littmann on the PATH')
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        sys.exit('cannot read %s: %s' % (on_one_line(path), getattr(e, 'strerror', None) or 'it is no text'))
    workflow = workflow_in(text)
    source = git('.', 'rev-parse', '--show-toplevel')
    place = tempfile.mkdtemp(prefix='littmann-job-')
    try:
        runner, commit = Runner(place, os.path.abspath(littmann), source), git(source, 'rev-parse', 'HEAD')
        if branch:
            theirs = git(source, 'rev-parse', '--verify', branch + '^{commit}')
            if run('git', '-C', source, 'merge-base', '--is-ancestor', theirs, 'HEAD').returncode == 0:
                sys.exit('%s has nothing that is not here already. Switch to the branch that the pull request goes into, and run this again' % branch)
            folder = runner.clone(commit)
            git(folder, 'merge', '-q', '--no-ff', '-m', 'What GitHub checks out', theirs)
            git(folder, 'push', '-q', 'origin', 'HEAD:refs/pull/merge')
            commit = git(folder, 'rev-parse', 'HEAD')
        values.setdefault('SKILL', os.path.dirname(HERE))
        values.setdefault('GITHUB_REF_NAME', git(source, 'rev-parse', '--abbrev-ref', 'HEAD'))
        jobs = runner.run_all(workflow, commit, LITTMANN=os.path.abspath(littmann), **values)
        for job in jobs:
            if job.code is None:
                print('== %s: skipped\n' % job.name)
                continue
            print('== %s: %s\n\nSteps that ran: %s\n\n%s\n' % (job.name, 'failed' if job.code else 'passed', ', '.join(job.steps), job.said.rstrip() or 'They said nothing.'))
            print('== Summary of %s\n\n%s\n' % (job.name, job.summary.rstrip() or 'It is empty.'))
        if os.path.isfile(os.path.join(place, 'pull.json')):
            with open(os.path.join(place, 'pull.json')) as f:
                pull = json.load(f)
            print('== Pull request from %s to %s: %s\n\n%s\n' % (pull['head'], pull['base'] or 'the default branch', pull['title'], pull['body'].rstrip()))
        failed = [job.name for job in jobs if job.code]
        print('== %s' % ('Failed: ' + ', '.join(failed) if failed else 'All passed'))
        return 1 if failed else 0
    finally:
        shutil.rmtree(place, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
