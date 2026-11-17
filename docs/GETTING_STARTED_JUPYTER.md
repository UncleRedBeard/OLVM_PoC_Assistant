# Getting started with Jupyter in VS Code

Install the tools and open a Jupyter notebook yourself in VS Code. This guide covers installation and access only.

**Current availability:** the OLVM PoC Assistant notebook has not been delivered yet. You can prepare the environment and confirm notebook access with a blank notebook.

## Install the tools

1. Install [Visual Studio Code](https://code.visualstudio.com/download) and [Python 3](https://www.python.org/downloads/) on the computer where you will use the notebook, using your organization's software installation process.
2. Open VS Code's **Extensions** view. Install **Python** and **Jupyter**, both published by Microsoft. VS Code opens `.ipynb` files in its notebook editor through the Jupyter extension. [Notebook setup reference](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)
3. Open a local working folder in VS Code. From the Command Palette, choose **Python: Create Environment**, select **venv**, and choose your installed Python interpreter. Use `.venv` as the environment name. [Environment setup reference](https://code.visualstudio.com/docs/python/environments)
4. Open a new VS Code terminal with that environment activated and run `python -m pip install ipykernel`. This supplies the Python kernel that runs notebook cells; the local VS Code workflow does not require installing the full `jupyter` package or configuring a separate Jupyter server. [Kernel requirements](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)

## Open the notebook

1. Once the PoC notebook is supplied, open its `.ipynb` file from VS Code's Explorer. To check access beforehand, use **Create: New Jupyter Notebook** from the Command Palette.
2. If VS Code asks about workspace trust, enable it only for the folder and contents you have reviewed and trust; Restricted Mode prevents notebook execution.
3. Choose **Select Kernel** at the top right, then your `.venv` Python environment. If it is not shown initially, choose **Select Another Kernel** and **Python Environments**. [Kernel selection](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)
4. In a blank notebook, enter `1 + 1` in one code cell and click its **Run** button. Output of `2` confirms access to the selected kernel. [Opening and running a notebook](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)

You are ready when the notebook opens and that local check returns `2`. This checks the notebook environment only; OLVM readiness checks belong in the PoC workflow.
