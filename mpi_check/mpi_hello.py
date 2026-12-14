# AI USE AND REFERENCES
#
# Written with support from AI assistants (ChatGPT, OpenAI,
# https://chatgpt.com; Claude, Anthropic, https://claude.ai). AI guided us on
# how to write a minimal mpi4py check and explained MPI ranks and
# communicators. We wrote and adapted the code, ran it on the cluster and
# checked the output (see README.md). Prompts (described; the exact wording
# was not kept): how to write a minimal mpi4py program that prints each
# rank, and what MPI ranks and communicators are.
# Reference: mpi4py tutorial, https://mpi4py.readthedocs.io/en/stable/tutorial.html

"""Minimal MPI check: every process prints its rank, the total, and its node."""
from mpi4py import MPI

comm = MPI.COMM_WORLD
print(f"rank {comm.Get_rank()} of {comm.Get_size()} on {MPI.Get_processor_name()}")
