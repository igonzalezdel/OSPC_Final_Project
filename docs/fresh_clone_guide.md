# Running the project from a fresh clone

This page explains how to check that the repository works from nothing, on the HPC cluster. It uses the small configuration of the README (five scenarios, seed 42), so the whole check takes a few minutes. Queue waiting time is separate.

## 1. Clone the repository

Open a terminal in JupyterLab (https://jupyter.iesci.tech:8085) and clone into a new, empty folder:

```bash
cd ~
git clone https://github.com/igonzalezdel/OSPC_Final_Project.git fresh_check
cd fresh_check
mkdir -p logs
```

Use a new folder name each time, so that old results are never mixed with new ones.

## 2. Automatic check (recommended)

The script `slurm/fresh_clone_check.sh` creates a temporary fresh clone, runs all four implementations, compares their outputs, executes the unit tests and reproduces the final analysis tables, plots and connection ranking. It prints PASSED or FAILED at the end.

```bash
sbatch slurm/fresh_clone_check.sh
squeue -u "$USER"
cat logs/fresh_clone_JOB_ID.out
```

Replace `JOB_ID` with the number printed by `sbatch`. The last line of the log should read `FRESH CLONE CHECK: PASSED`. Use `sbatch slurm/fresh_clone_check.sh BRANCH` to check a branch other than `main`.

## 3. The same check by hand

Load the environment (the same modules as in the automatic check):

```bash
type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash
module load SciPy-bundle/2023.11-gfbf-2023b
module load mpi4py/3.1.5-gompi-2023b
module load matplotlib/3.8.2-gfbf-2023b
```

Run the four versions on the same five scenarios:

```bash
python -m src.simulation --scenarios 5 --seed 42 --out results/fc_seq
python -m src.parallel --workers 2 --scenarios 5 --seed 42 --kernel python --out results/fc_par
python -m src.parallel --workers 2 --scenarios 5 --seed 42 --kernel numpy --out results/fc_numpy
srun -n 2 --cpus-per-task=2 python -m src.mpi_simulation --scenarios 5 --seed 42 --out results/fc_mpi
```

The `srun` command needs a Slurm allocation, for example `salloc --ntasks=2 --cpus-per-task=2`, or run it inside `sbatch`.

Compare the outputs. All three commands must print nothing:

```bash
diff -q results/fc_seq/scenarios.csv results/fc_par/scenarios.csv
diff -q results/fc_seq/scenarios.csv results/fc_numpy/scenarios.csv
diff -q results/fc_seq/scenarios.csv results/fc_mpi/scenarios.csv
```

Run the unit tests:

```bash
python -m unittest tests.test_sequential tests.test_scenarios tests.test_simulation tests.test_parallel tests.test_correctness tests.test_madrid_dataset tests.test_mpi_simulation
```

All tests should pass. One test is skipped when `mpi4py` or `mpirun` is not available.

To also reproduce the final analysis tables, plots and connection ranking, use the automatic check in Section 2.

## 4. If something fails

| Symptom | Likely cause |
|---|---|
| `ModuleNotFoundError: numpy` | The modules were not loaded in this terminal. Repeat the `module load` lines. |
| `No module named mpi4py` | The `mpi4py/3.1.5-gompi-2023b` module is missing. Do not use `pip install`. |
| MPI starts two separate runs of "1 ranks" | The program was started without `srun`, or the MPI module does not match. Use `srun`. |
| `diff` prints differences | A real error. Note the job ID and commit and report it to the team. |

## 5. Verified so far

| What | Where | Result |
|---|---|---|
| Sequential and multiprocessing (2 workers) runs, and unit tests, in a fresh clone | Linux machine outside the cluster, commit `a5cf4c7` | Identical `scenarios.csv`; 52 unit tests pass (1 skipped) |
| Full check with `srun` and the cluster modules | HPC cluster | PASSED: job 44723, node fortran, commit 8fe9fb5, 2026-12-11 ([log](validation/fresh_clone_44723.out)) |

## AI USE AND REFERENCES

We used Claude (Anthropic, https://claude.ai) and ChatGPT (OpenAI, https://chatgpt.com) as supporting tools in the development, verification and documentation of the fresh-clone procedure.

Claude assisted with the development and subsequent updates of the automated verification script and with troubleshooting the unit test import issue. ChatGPT assisted with reviewing and updating the manual instructions to ensure consistency with the automated script.

The prompts used include requests for guidance on checking the existing verification workflow, updating the manual instructions to cover all four implementations and preserving the original structure of the documentation.

We verified the complete procedure on the University HPC cluster, where the final fresh-clone check passed in 49 seconds (Slurm job 44723).

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- [Project README](../README.md)
- [Fresh-clone verification script](../slurm/fresh_clone_check.sh)
- [HPC verification log](validation/fresh_clone_44723.out)
