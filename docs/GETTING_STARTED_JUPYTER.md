# Getting started with Jupyter in VS Code

Install the tools and open a Jupyter notebook yourself in VS Code. This guide covers installation and access only.

The notebook opens with a blank plan. Its seven tabs cover readiness, preparation, deployment, storage and networking, the template and test VM, live migration, and host maintenance.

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

Access is ready when **Practice** and **Customer deployment** appear under the code cell. Choose **Practice** for a workshop. If you landed lower in the tutorial, select the startup code cell, open the Command Palette, and choose **Notebook: Focus In Active Cell Output**.

If VS Code shows **Restricted Mode**, use **Manage** to review workspace trust for this project folder. If Python reports a missing module, compare the kernel path with the interpreter where you installed the requirements. If the selected kernel starts but the output stays blank after trusting the folder, open the Command Palette and choose **Developer: Reload Window**. Reopen the notebook, confirm the project kernel and run the startup cell again. **Jupyter: Show Output** shows the kernel path and startup errors.

Its local validation status is recorded in the [project README](../README.md#planned-host-maintenance-continuation).
