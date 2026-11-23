# Getting started with Jupyter in VS Code

Install the tools and open a Jupyter notebook yourself in VS Code. This guide covers installation and access only.

**Current availability:** the [OLVM PoC notebook](../notebooks/olvm_poc_assistant.ipynb) includes the opening experience, Checkpoint A, Checkpoint B and a Deploy and verify tab tested locally with synthetic evidence. Both deployment choices were exercised with synthetic evidence in native VS Code; see the [tested environment and limits](../README.md#notebook-checks-and-validation). The Storage and networks tab was accepted on 20 November 2026 for bounded local synthetic use. The new **Template and test VM** tab adds five stages and schema 6 save/reopen, validated locally with synthetic evidence in native VS Code on 21 November 2026 after 265 offline tests passed. Live migration and Host maintenance are also implemented and accepted for bounded local synthetic use. The administrator still performs every native action; it is not an installer.

## Install the tools

1. Install [Visual Studio Code](https://code.visualstudio.com/download) and [Python 3.10 or newer](https://www.python.org/downloads/) on the computer where you will use the notebook, using your organization's software installation process.
2. Open VS Code's **Extensions** view. Install **Python** and **Jupyter**, both published by Microsoft. VS Code opens `.ipynb` files in its notebook editor through the Jupyter extension. [Notebook setup reference](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)
3. Open the supplied project's root folder in VS Code, keeping the `notebooks` folder and its helper files together. If VS Code asks about workspace trust, enable it only for the folder and contents you have reviewed and trust. Restricted Mode limits extensions and prevents notebook execution.
4. Open **View → Command Palette**, choose **Python: Create Environment**, select **venv**, and choose your installed Python interpreter. Use `.venv` as the environment name. If prompted to select dependencies, choose **Skip package installation**; install the requirements in the next step. [Environment setup reference](https://code.visualstudio.com/docs/python/environments)
5. Open **Terminal → New Terminal** with that environment activated; the prompt normally shows `(.venv)`. Run `python -c "import sys; print(sys.executable)"` and confirm the path points inside the project's `.venv` folder. From the project root, run `python -m pip install -r notebooks/requirements.txt`. This supplies `ipykernel` for notebook execution and `ipywidgets` for the controls. The local VS Code workflow does not require a separate Jupyter server. [Kernel requirements](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management), [widget installation](https://ipywidgets.readthedocs.io/en/stable/user_install.html)

## Open the notebook

1. Open `notebooks/olvm_poc_assistant.ipynb` from VS Code's Explorer.
2. Choose **Select Kernel** at the top right, then your `.venv` Python environment. If it is not shown initially, choose **Select Another Kernel** and **Python Environments**. [Kernel selection](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)
3. Read the introduction, then click **Run** on the code cell below “Start the interactive readiness workflow.” A deployment dropdown should appear below it. [Opening and running a notebook](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)

Access is ready when the notebook opens and the deployment dropdown appears. If Python reports a missing module, confirm the selected kernel is the same environment where you installed the requirements. If only widget text appears, confirm Microsoft's Jupyter extension is enabled and reopen the notebook. OLVM guidance and session controls are explained inside the notebook.

The running notebook has seven tabs, ending with **Template and test VM**,
**Live migration**, and **Host maintenance**. Follow the guidance and practice controls inside the notebook.
Its local validation status is recorded in the [project README](../README.md#planned-host-maintenance-continuation).
