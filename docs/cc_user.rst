First Steps at Coffea-Casa @ UNL
==========================
Prerequisites
-------------
The primary mode of analysis with coffea-casa is `coffea <https://coffea-hep.readthedocs.io>`_. Coffea provides plenty of examples to users in its `documentation <https://coffea-hep.readthedocs.io/en/latest/examples.html>`_. Further resources, meant to run specifically on coffea-casa, can be found in the sidebar under the "Gallery of Coffea-casa Examples" section or the appropriate repository `here <https://github.com/CoffeaTeam/coffea-casa-tutorials>`_.

Knowledge of `Python <https://docs.python.org/3/tutorial/>`_ is assumed. The standard environment for coffea analyses is within `Jupyter Notebooks <https://jupyter.org/>`_, which allow for dynamic, block-by-block execution of code. Coffea-casa employs the `JupyterLab <https://jupyterlab.readthedocs.io/en/stable/user/interface.html>`_ interface. JupyterLab is designed for hosting Jupyter Notebooks on the web and permits the usage of additional features within its environment, including Git access, compatibility with cluster computing tools, and much, much more.

If you aren't familiar with any of these tools, please click on the links above and get acquainted with how they work before delving into coffea-casa.

Access
------
.. important::
    For CMS or opendata files, please see the relevant sections for coffea-casa at T2 Nebraska. For ATLAS files, see coffea-casa at UChicago.

There are two access points to the Coffea-casa AF @ T2 Nebraska. The site at `https://coffea-opendata.casa <https://coffea-opendata.casa>`_ is for Opendata and can be accessed through any CILogon identity provider, though it will not be able to process any files that require authentication. 

.. image:: _static/cc-login.png
   :alt: Access to Opendata Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center
   
.. important::
   **Remember that to access this instance you need to register: click "Register for access".
   (We have limited resources available and can't provide access to everyone under CILogon).**

The other at `https://coffea.casa <https://coffea.casa>`_ is for CMS data and can be accessed through the CMS AuthZ instance; this site is capable of handling all CMS files and uses tokens for authentication.

.. image:: _static/coffea-casa-enter.png
   :alt: Access to Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center
   
Another coffea-casa instance exists for the AF @ UChicago, which is meant to be used with ATLAS data. You can accesss it at `https://coffea.af.uchicago.edu`_.

.. image:: _static/coffea.af.uchicago.edu_hub_login.png
   :alt: Access to Coffea-casa Analysis Facility @ UChicago
   :width: 65%
   :align: center

See the appropriate section below if you need help going through the registration process for either access point.

Opendata CILogon Authentication Instance
`````````````````````````````````````````
.. important::
   This section applies only to the Opendata Coffea-Casa instance.

Currently Opendata Coffea-Casa supports any CILogon identity provider. Select your identity provider:


.. image:: _static/cc-cilogon.png
   :alt: Select your identity provider for CILogon Authz authentification to access Opendata Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center

For accessing Opendata Coffea-Casa, we are offering a self-signup registration form with approval.

.. image:: _static/cc-reg1.png
   :alt: Fill out the registration form for access to Opendata Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center

Click to proceed to the next stage:

.. image:: _static/cc-reg2.png
   :alt: Check the information in the registration form is correct (form should already be prefilled).
   :width: 65%
   :align: center

Click to proceed to the next stage:

.. image:: _static/cc-request.png
   :alt: Request for approval was sent.
   :width: 65%
   :align: center

If you see the next window, it means that the registration request was sent succesfully!

.. important::
   **After this step please wait until you get approved by an administrator!**

After your request is approved, you will receive an email, where you will simply need to click a link:

.. image:: _static/cc-email.png
   :alt:  Example of email you should receive after registration.
   :width: 65%
   :align: center

Voila! Now you can login to Opendata Coffea-Casa. Click on "Authorized Users Only: Sign in with OAuth 2.0" to do so:

.. image:: _static/cc-enter.png
   :alt:  Start directly use Opendata Coffea-Casa: click here to "Authorized Users Only: Sign in with OAuth 2.0".
   :width: 65%
   :align: center

CMS AuthZ Authentication Instance
```````````````````````````````````
.. important::
   This section applies only to the CMS Coffea-Casa instance.
   
Currently Coffea-Casa Analysis Facility @ T2 Nebraska supports any member of CMS VO organisation.

To access it please sign in or sign up using ``Apply for an account``.

.. image:: _static/coffea-casa-authz.png
   :alt: CMS Authz authentification to Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center


.. image:: _static/coffea-casa-authz-approval.png
   :alt: Approval required for CMS Authz authentification to Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center
   
ATLAS AuthZ Authentication Instance
```````````````````````````````````
Currently Coffea-Casa Analysis Facility @ UChicago can support any member of ATLAS.

Sign in with your ATLAS CERN credential:

.. image:: _static/atlas-auth.web.cern.ch_login.png
   :alt: ATLAS Authz authentification to Coffea-casa Analysis Facility @ UChicago
   :width: 65%
   :align: center


.. image:: _static/coffea-casa-authz-approval.png
   :alt: Approval required for CMS Authz authentification to Coffea-casa Analysis Facility @ UChicago
   :width: 65%
   :align: center


Docker Image Selection
----------------------

The default image is preloaded with *coffea*, *Dask*, and *HTCondor* and you should select it:

.. image:: _static/coffea-casa-image.png
    :alt:  Coffea Casa analysis image available at Coffea-casa Analysis Facility @ T2 Nebraska
    :width: 65%
    :align: center


This will forward you to your own personal Jupyterhub instance running at Analysis Facility @ T2 Nebraska:

.. image:: _static/coffea-casa-start.png
   :alt: Jupyterhub instance together with Dask Labextention powered cluster available at Opendata Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 100%
   :align: center


Cluster Resources in Coffea-Casa Analysis Facility @ T2 Nebraska
----------------------------------------------------------------
By default, the Coffea-casa Dask cluster should provide you with a scheduler and workers, which you can see by clicking on the colored Dask icon in the left sidebar.

.. image:: _static/coffea-casa-startr.png
   :alt: Default Dask Labextention powered cluster available Opendata Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center

As soon as you start your computations, you will notice that available resources at the Opendata Coffea-Casa Analysis Facility @ T2 Nebraska autoscale depending on the resources available in the HTCondor pool at Nebraska Tier 2.


.. image:: _static/coffea-casa-labext.png
   :alt: Autoscaling with Dask Labextention powered cluster available at Opendata Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center

Each Dask worker runs as an HTCondor job. All users submit under the same HTCondor owner, so ``CoffeaCasaCluster`` labels every job with your JupyterHub user name: ``condor_q`` shows it as the batch name ``coffea-casa-<user>``, and ``condor_q -constraint 'CoffeaCasaUser == "<user>"'`` lists only your jobs.

Cluster Hardware Specifications
````````````````````````````````

The Coffea-Casa Analysis Facility @ T2 Nebraska runs on the following infrastructure:

.. list-table::
   :widths: 30 70
   :header-rows: 0

   * - **Operating System**
     - AlmaLinux 9.7
   * - **Kubernetes Version**
     - 1.34.5
   * - **GPU Resources**
     - 2× NVIDIA L40S (available for GPU-accelerated workloads)

.. note::
   GPU resources (NVIDIA L40S) are available for users who require accelerated computing. Contact the facility administrators if you would like to make use of GPU nodes in your analysis.
   

Opening a New Console or File
-----------------------------
There are three ways by which you can open a new tab within coffea-casa. Two are located within the **File** menu at the very top of the JupyterLab interface: *New* and *New Launcher.*

.. image:: _static/coffea-casa-newtab.png
   :alt: The File menu of the coffea-casa JupyterLab interface.
   :width: 65%
   :align: center
   
The *New* dropdown menu allows you to open the console or a file of a specified format directly. The *New Launcher* option creates a new tab with buttons that permit you to launch a console or a new file, exactly like the interface you are shown when you first open coffea-casa.

The final way is specific to the **File Browser** tab of the sidebar.

.. image:: _static/coffea-casa-newlauncher.png
   :alt: The File Browser tab of the coffea-casa JupyterLab interface, showcasing the New Launcher button.
   :width: 65%
   :align: center

This behaves exactly like the *New Launcher* option above.

.. note::

    Regardless of the method you use to open a new file, the file will be saved to the current directory of your **File Browser.**

Changing the JupyterLab Theme
-----------------------------
JupyterLab comes with a light, a dark and a high-contrast dark theme. Switch between them in the **Settings → Theme** menu. In the same menu, *Synchronize with System Settings* follows your operating system's light/dark preference.

You can also install additional themes yourself. Most themes for JupyterLab 4 are distributed as pip packages, for example:

* `jupyterlab-night <https://pypi.org/project/jupyterlab-night/>`_
* `jupyterlab_materialdarker <https://pypi.org/project/jupyterlab_materialdarker/>`_
* `jupyterlab-theme-solarized-dark <https://pypi.org/project/jupyterlab-theme-solarized-dark/>`_
* `jupyterlab-horizon-theme <https://pypi.org/project/jupyterlab-horizon-theme/>`_

Install one with ``--user`` from a terminal, so it goes to your home directory and is kept when your server restarts:

.. code-block:: bash

    pip install --user jupyterlab-night

Then restart your server: **File → Hub Control Panel → Stop My Server**, then **Start My Server**. The new theme now appears in the **Settings → Theme** menu. To remove it, run ``pip uninstall jupyterlab-night`` and restart the server again.

.. note::

    Only themes built for JupyterLab 4 work. Themes for older JupyterLab versions, such as those from the `jupyterlab-themes <https://github.com/arbennett/jupyterlab-themes>`_ collection, don't load in JupyterLab 4. Check that the package's description mentions JupyterLab 4 before installing it.
Your Files and Server Restarts
------------------------------
Your home directory is stored on a persistent volume. Stopping and restarting your server (**File → Hub Control Panel**) starts a fresh container, but your home directory is kept: files, cloned repositories and their uncommitted changes, and anything you installed with ``pip install --user`` are still there afterwards. Anything outside your home directory, such as packages installed into the image's own environment in ``/usr/local``, is lost.

JupyterLab also remembers which tabs were open and restores them after a restart. To start with a clean layout, open your JupyterLab URL with ``?reset`` added, for example ``https://coffea.casa/user/<your-username>/lab?reset``. This only closes the tabs; it doesn't delete any files.

To delete a file or folder, including a cloned repository, right-click it in the **File Browser** and choose **Delete**. Deleting is permanent: there is no trash to restore from. You can also delete a folder from a terminal:

.. code-block:: bash

    rm -rf ~/my-old-repo


Long-Running Work and Idle Servers
----------------------------------
To free resources for other users, servers that show no activity for a while are stopped automatically (after one hour by default; each facility can set its own limit). Stopping a server ends everything running in it, but files in your home directory are kept.

Work that is still running counts as activity, even after you close the browser tab:

* a notebook cell that is executing, including one that prints nothing for hours;
* a command running in a JupyterLab terminal, including one started in the background with ``nohup command &``, as long as the terminal itself isn't shut down (closing its tab is fine).

Commands running inside **tmux** or **screen**, or started with ``setsid`` or ``disown``, are not detected, because they run outside the terminal's shell. Start long commands directly in the terminal, or with ``nohup``, instead.

For analyses that run for many hours, consider splitting the work, for example processing one dataset or group of datasets per run. Shorter runs are easier to restart if something goes wrong, and very large Dask graphs take a long time to submit.

Using Git
---------

Cloning a repository in the Coffea-casa Analysis Facility @ T2 Nebraska is simple, though it can be a little confusing because it is spread across two tabs in the sidebar: the *File Browser* and the *Git* tabs.

In order to clone a repository, first go to the Git tab. It should look like this:

.. image:: _static/git.png
   :alt: The Git tab at Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center

Simply click the appropriate button (initialize a repository, or clone a repository) and you'll be hooked up to GitHub. This should then take you to the *File Browser* tab, which is where you can see all of the repositories you have cloned in your JupyterLab instance. The File Browser should look like this:

.. image:: _static/browser.png
   :alt: The File Browser tab at Coffea-casa Analysis Facility @ T2 Nebraska
   :width: 65%
   :align: center

If you wish to change repositories, simply click the folder button to enter the root directory. If you are in the root directory, the Git tab will reset and allow you to clone another repository.

If you wish to commit, push, or pull from the repository you currently have active in the File Browser, then you can return to the Git tab. It should change to look like this, so long as you have a repository open in the File Browser:

.. image:: _static/git2.png
   :alt: The Git tab at Coffea-casa Analysis Facility @ T2 Nebraska, after a repository is activated
   :width: 65%
   :align: center

The buttons in the top right allow for pulling and pushing respectively. When you have edited files in a directory, they will show up under the *Changed* category, at which point you can hit the **+** to add them to a commit (at which point they will show up under *Staged*). Filling out the box at the bottom of the sidebar will file your commit, and prepare it for you to push.

Versioning Notebooks
--------------------
Git is the way to keep a history of your notebooks: commit whenever you reach a state you may want to return to, and use branches or tags to keep different versions of an analysis apart. Notebooks are JSON files that also store their outputs, though, so plain ``git diff`` output is hard to read and repositories grow quickly. Coffea-casa includes three tools that help.

**See what changed in a notebook (nbdime).** In the Git tab, click a changed notebook to see a cell-by-cell diff instead of raw JSON. To get the same in a terminal, enable nbdime for ``git diff`` and ``git merge`` once:

.. code-block:: bash

    nbdime config-git --enable --global

This is stored in ``~/.gitconfig`` and applies to all your repositories. ``nbdiff-web old.ipynb new.ipynb`` compares two notebooks directly.

**Keep outputs out of commits (nbstripout).** Run this once in each repository:

.. code-block:: bash

    cd ~/my-analysis
    nbstripout --install

Git then removes outputs and execution counts from notebooks as they are committed. The notebooks you have open keep their outputs; only the committed copies are smaller and their diffs show code changes only.

**Version a notebook as a Python script (jupytext).** jupytext pairs a notebook with a ``.py`` file and keeps both in sync, so you can commit the script, review changes as ordinary code, and run it outside Jupyter:

.. code-block:: bash

    jupytext --set-formats ipynb,py:percent analysis.ipynb

JupyterLab then saves ``analysis.py`` alongside ``analysis.ipynb`` every time you save the notebook, and opening either file shows the same notebook. You can also pair a notebook from the command palette (**View → Activate Command Palette**, then search for "Pair Notebook with percent Script").

.. note::

    JupyterLab's own **File → Save and Create Checkpoint** keeps only one checkpoint per notebook, which the next one overwrites. Use Git commits for any version you want to keep.

Using AI Assistants (MCP)
-------------------------
Your server exposes a `Model Context Protocol <https://modelcontextprotocol.io>`_ endpoint, provided by `jupyter-mcp-server <https://github.com/datalayer/jupyter-mcp-server>`_. An AI assistant such as Claude Code can use it to list, read and edit your notebooks and run cells in their kernels, and its edits appear live in your open JupyterLab tab.

1. Start your server.
2. Create a token on the Hub's **Token** page (``https://<hub>/hub/token``). Give it a note and an expiry, and keep it secret: it gives full access to your server.
3. Connect your assistant to ``https://<hub>/user/<your username>/mcp``, for example with Claude Code:

.. code-block:: bash

    claude mcp add coffea-casa --transport http \
      "https://<hub>/user/<your username>/mcp" \
      --header "Authorization: Bearer <your token>"

The endpoint only works while your server is running, and only with your own token. Revoke the token on the **Token** page when you no longer need it.

.. note::

    Real-time collaboration is enabled, so notebooks are saved automatically as you type.

Using XCache
-------
.. important::
   This section applies only to the CMS Coffea-Casa instance.
   
When we use CMS data, we generally require certificates or we will be faced with authentication errors. Coffea-casa handles the issue of certificates internally through xcache tokens so that its users do not explicitly have to import their certificates, though this dynamic requires adjustiment of the redirector portion of the path to the root file requested. 

Let's say we wish to request the file:

.. code-block:: bash

    root://cmsxrootd.fnal.gov//store/data/Run2018A/DoubleMuon/NANOAOD/02Apr2020-v1/30000/0555868D-6B32-D249-9ED1-6B9A6AABDAF7.root

Then we would replace the ``cmsxrootd.fnal.gov`` redirector with the ``xcache`` redirector:

.. code-block:: bash

    root://xcache//store/data/Run2018A/DoubleMuon/NANOAOD/02Apr2020-v1/30000/0555868D-6B32-D249-9ED1-6B9A6AABDAF7.root
    
Now, we will be able to access our data.

In addition to handling authentication, XCache will cache files so that they are able to be pulled more quickly in subsequent runs of the analysis. It should be expected, then, that the first analysis run with a new coffea-casa file will run slower than ones which follow afterwards.

The ``xcache`` hostname is resolved to the facility's XCache server through the ``XCACHE_HOST`` (and optional ``XCACHE_PORT``) environment variable. ``CoffeaCasaCluster`` passes the notebook's values of these variables to its HTCondor workers, so workers read through the same XCache as your notebook. Facility administrators set them in the Helm chart (``jupyterhub.singleuser.extraEnv``).

Finding Datasets with DAS
-------------------------
.. important::
   This section applies only to the CMS Coffea-Casa instance.

The notebook image includes ``dasgoclient``, the command-line client for the CMS Data Aggregation System (DAS). Run it from a terminal, or from a notebook with ``!``:

.. code-block:: bash

    voms-proxy-init -voms cms -rfc
    dasgoclient -query="file dataset=/DoubleMuon/Run2018A-02Apr2020-v1/NANOAOD"

DAS needs a VOMS proxy (``X509_USER_PROXY``, or the default ``/tmp/x509up_u<uid>`` that ``voms-proxy-init`` writes). The facility's XCache token is not accepted by DAS, so ``dasgoclient`` ignores ``BEARER_TOKEN_FILE``; if you have a CMS token that DAS accepts, pass it with ``-token <file>``. The returned ``/store/...`` paths can be read through XCache as described above.

ServiceX
--------
When dealing with very large datasets it is often better to do initial data filtering and augmentation using `ServiceX <https://iris-hep.org/projects/servicex>`_.
ServiceX transformations produce their output as an Awkward Array. The array can then be used in a regular Coffea processor. Here is a schema explaining the workflow:

.. image:: _static/servicex-coffea-workflow.png
   :alt: ServiceX and Coffea-Casa workflow schema.
   :width: 65%
   :align: center

ServiceX at coffea.casa (CMS)
`````````````````````````````

The CMS facility at `coffea.casa <https://coffea.casa>`_ runs its own ServiceX instance (uproot and uproot-raw transformers, CMS Rucio and XRootD input). It authenticates you with CMS IAM, the same account you use to log in to coffea.casa, so there is nothing to register.

When your notebook server starts, the hub uses your CMS IAM login to get your personal ServiceX token and writes it, together with the endpoint, into ``~/.servicex``:

.. code-block:: yaml

    api_endpoints:
      - name: uproot
        endpoint: http://cmsaf-servicex-servicex-app:8000
        type: uproot
        token: <your ServiceX token>

The ServiceX client reads this file automatically, so selecting the endpoint by name is enough:

.. code-block:: python

    from servicex import deliver, dataset, query

    spec = {"Sample": [{
        "Name": "muons",
        "Dataset": dataset.Rucio("cms:/DoubleMuon/Run2018A-02Apr2020-v1/NANOAOD"),
        "Query": query.UprootRaw([{"treename": "Events", "filter_name": ["nMuon", "Muon_pt"]}]),
        "NFiles": 1,
    }]}
    files = deliver(spec, servicex_name="uproot")

.. note::
   The token is provisioned only by notebook images that support it (the
   ``[Experimental]`` profiles from release 2026.11.30 on; other profiles will
   follow). Check with ``grep -c token ~/.servicex``: ``1`` means you are set.
   If you get ``401`` errors, or the token line is missing, restart your server
   from *File → Hub Control Panel*. If it is still missing, log in to the
   `ServiceX dashboard <https://cmsaf-servicex.servicex.cmsaf-prod.flatiron.hollandhpc.org>`_
   with CMS IAM and download ``servicex.yaml`` from your profile page into your
   working directory.

ServiceX at UChicago (ATLAS)
````````````````````````````

.. important::
   This subsection applies only to the ATLAS Coffea-Casa instance at UChicago.

There are two different UC AF-deployed ServiceX instances. The only difference between them is the type of input data they are capable of processing.
`Uproot <https://uproot-atlas.servicex.af.uchicago.edu/>`_ processes any kind of "flat" ROOT files, while `xAOD <https://xaod.servicex.af.uchicago.edu/>`_ processes only Rucio registered xAOD files.

To use them one has to register and get approved. Sign in will lead you to a Globus registration page where you may choose to use an account connected to your institution:

.. image:: _static/servicex-registration.png
   :alt: ServiceX registration.
   :width: 65%
   :align: center

Once approved, you will be able to see the status of your requests in the dashboard:

.. image:: _static/servicex-dashboard.png
   :alt: ServiceX dashboard.
   :width: 65%
   :align: center

For your code to be able to authenticate your requests you need to download a servicex.yaml file, which should be placed in your working directory. The file is downloaded from your profile page:

.. image:: _static/servicex-profile.png
   :alt: ServiceX profile.
   :width: 65%
   :align: center

For an example analysis using ServiceX and Coffea look `here. <https://github.com/iris-hep/analysis-grand-challenge/blob/main/workshops/agctools2021/HZZ_analysis_pipeline/HZZ_analysis_pipeline.ipynb>`_

Opendata Example
-------
In this example (which corresponds to `ADL Benchmark 1 <https://github.com/CoffeaTeam/coffea-casa-tutorials/blob/master/examples/example1.ipynb>`_), we'll try to run a simple analysis example on the Coffea-Casa Analysis Facility. We will use the ``coffea_casa`` wrapper library, which allows use of pre-configured settings for HTCondor configuration and Dask scheduler/worker images.

Our goal in this `toy` analysis is to plot the missing transverse energy (*MET*) of all events from a sample dataset; this data was converted from 2012 CMS Open Data (17 GB, 54 million events), and is available in public EOS (root://eospublic.cern.ch//eos/root-eos/benchmark/Run2012B_SingleMu.root).

First, we need to import the ``coffea`` libraries used in this example:

.. code-block:: python

    import numpy as np
    %matplotlib inline
    from coffea import hist
    import coffea.processor as processor
    import awkward as ak
    from coffea.nanoevents import schemas
    
To select the aforementioned data in a coffea-friendly syntax, we employ a dictionary of datasets, where each dataset (key) corresponds to a list of files (values):

.. code-block:: python

    fileset = {'SingleMu' : ["root://eospublic.cern.ch//eos/root-eos/benchmark/Run2012B_SingleMu.root"]}

Coffea provides the coffea.processor module, where users may write their analysis code without worrying about the details of efficient parallelization, assuming that the parallelization is a trivial map-reduce operation (e.g., filling histograms and adding them together).

.. code-block:: python

    # This program plots an event-level variable (in this case, MET, but switching it is as easy as a dict-key change). It also demonstrates an easy use of the book-keeping cutflow tool, to keep track of the number of events processed.

    # The processor class bundles our data analysis together while giving us some helpful tools.  It also leaves looping and chunks to the framework instead of us.
    class Processor(processor.ProcessorABC):
        def __init__(self):
            # Bins and categories for the histogram are defined here. For format, see https://coffeateam.github.io/coffea/stubs/coffea.hist.hist_tools.Hist.html && https://coffeateam.github.io/coffea/stubs/coffea.hist.hist_tools.Bin.html
            dataset_axis = hist.Cat("dataset", "")
            MET_axis = hist.Bin("MET", "MET [GeV]", 50, 0, 100)
        
            # The accumulator keeps our data chunks together for histogramming. It also gives us cutflow, which can be used to keep track of data.
            self._accumulator = processor.dict_accumulator({
                'MET': hist.Hist("Counts", dataset_axis, MET_axis),
                'cutflow': processor.defaultdict_accumulator(int)
            })
    
        @property
        def accumulator(self):
            return self._accumulator
    
        def process(self, events):
            output = self.accumulator.identity()
        
            # This is where we do our actual analysis. The dataset has columns similar to the TTree's; events.columns can tell you them, or events.[object].columns for deeper depth.
            dataset = events.metadata["dataset"]
            MET = events.MET.pt
        
            # We can define a new key for cutflow (in this case 'all events'). Then we can put values into it. We need += because it's per-chunk (demonstrated below)
            output['cutflow']['all events'] += ak.size(MET)
            output['cutflow']['number of chunks'] += 1
        
            # This fills our histogram once our data is collected. The hist key ('MET=') will be defined in the bin in __init__.
            output['MET'].fill(dataset=dataset, MET=MET)
            return output

        def postprocess(self, accumulator):
            return accumulator
            
With our data in our fileset variable and our processor ready to go, we simply need to connect to the Dask Labextention-powered cluster available within the Coffea-Casa Analysis Facility @ T2 Nebraska. This can be done by dragging the scheduler into the notebook, or by manually typing the following:

.. code-block:: python

    from dask.distributed import Client
    client = Client("tls://localhost:8786")

Then we bundle everything up to run our job, making use of the Dask executor. We must point it to our client as defined above. In the Runner, we specify that we want to make use of the NanoAODSchema (as our input file is a NanoAOD).

.. code-block:: python

    executor = processor.DaskExecutor(client=client)
    run = processor.Runner(executor=executor,
                            schema=schemas.NanoAODSchema,
                            savemetrics=True
                          )

    output, metrics = run(fileset, "Events", processor_instance=Processor())

The final step is to generates a 1D histogram from the data output to the 'MET' key. fill_opts are optional arguments to fill the graph (default is a line).

.. code-block:: python

    hist.plot1d(output['MET'], overlay='dataset', fill_opts={'edgecolor': (0,0,0,0.3), 'alpha': 0.8})

As a result you should see the following plot:

.. image:: _static/example1-plot.png
   :alt: Final plot that you should see at the end of example
   :width: 65%
   :align: center

CMS Example
-------
.. important::
   This section applies only to the CMS Coffea-Casa instance.
   
Now we will try to run a short example, using CMS data, which corresponds to plotting the `dimuon Z-peak <https://github.com/CoffeaTeam/coffea-casa-tutorials/blob/master/examples/zpeak_example.ipynb>`_. We use dimuon data which consists of ~3 million events at ~2.7 GB which belongs to the ``/DoubleMuon/Run2018A-02Apr2020-v1/NANOAOD`` dataset.

We import some common coffea libraries used in this example:

.. code-block:: python

    import numpy as np
    from coffea import hist
    from coffea.analysis_objects import JaggedCandidateArray
    import coffea.processor as processor
    %matplotlib inline
    
To select the aforementioned data in a coffea-friendly syntax, we employ a dictionary of datasets, where each dataset (key) corresponds to a list of files (values):

.. code-block:: python

    fileset = {'DoubleMu' : ['root://xcache//store/data/Run2018A/DoubleMuon/NANOAOD/02Apr2020-v1/30000/0555868D-6B32-D249-9ED1-6B9A6AABDAF7.root',
                            'root://xcache//store/data/Run2018A/DoubleMuon/NANOAOD/02Apr2020-v1/30000/07796DC0-9F65-F940-AAD1-FE82262B4B03.root',
                            'root://xcache//store/data/Run2018A/DoubleMuon/NANOAOD/02Apr2020-v1/30000/09BED5A5-E6CC-AC4E-9344-B60B3A186CFA.root']}

Coffea provides the coffea.processor module, where users may write their analysis code without worrying about the details of efficient parallelization, assuming that the parallelization is a trivial map-reduce operation (e.g., filling histograms and adding them together).

.. code-block:: python

    class Processor(processor.ProcessorABC):
        def __init__(self):
            dataset_axis = hist.Cat("dataset", "Dataset")
            dimu_mass_axis = hist.Bin("dimu_mass", "$\mu\mu$ Mass [GeV]", 50, 20, 120)
        
            self._accumulator = processor.dict_accumulator({
                'dimu_mass': hist.Hist("Counts", dataset_axis, dimu_mass_axis),
            })
    
        @property
        def accumulator(self):
            return self._accumulator
    
        def process(self, events):
            output = self.accumulator.identity()
        
            dataset = events.metadata["dataset"]
        
            mu = events.Muon
            # Select events with 2 muons whose charges cancel out (Zs are charge-neutral).
            dimu_neutral = mu[(ak.num(mu) == 2) & (ak.sum(mu.charge, axis=1) == 0)]
            # Add together muon pair p4's, find dimuon mass.
            dimu_mass = (dimu_neutral[:, 0] + dimu_neutral[:, 1]).mass
            # Plot dimuon mass.
            output['dimu_mass'].fill(dataset=dataset, dimu_mass=dimu_mass)
            return output

        def postprocess(self, accumulator):
            return accumulator


With our data in our fileset variable and our processor ready to go, we simply need to connect to the Dask Labextention-powered cluster available within the Coffea-Casa Analysis Facility @ T2 Nebraska. This can be done by dragging the scheduler into the notebook, or by manually typing the following:

.. code-block:: python

    from dask.distributed import Client
    client = Client("tls://localhost:8786")

Then we bundle everything up to run our job, making use of the Dask executor. To do this, we must point to a client within executor_args.

.. code-block:: python

    executor = processor.DaskExecutor(client=client)
    run = processor.Runner(executor=executor,
                            schema=schemas.NanoAODSchema,
                          )

    output = run(fileset, "Events", processor_instance=Processor())

The final step is to generates a 1D histogram from the data output to the 'MET' key. fill_opts are optional arguments to fill the graph (default is a line).

.. code-block:: python

    hist.plot1d(output['dimu_mass'], overlay='dataset', fill_opts={'edgecolor': (0,0,0,0.3), 'alpha': 0.8})

As a result you should see the following plot:

.. image:: _static/examplezpeak-plot.png
   :alt: Final plot that you should see at the end of example
   :width: 65%
   :align: center
   
ATLAS Examples
----------------
.. important::
   This section applies only to the ATLAS Coffea-Casa instance.

The notebooks about columnar data analysis with DAOD_PHYSLITE `here<https://github.com/nikoladze/agc-tools-workshop-2021-physlite>`_ may be useful as a reference.