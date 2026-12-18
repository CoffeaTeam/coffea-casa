.. _index:

.. py:currentmodule:: coffea_casa


Welcome to the Coffea-Casa Project!
==============================================================================================================


**Coffea-casa** is a prototype of an analysis facility that provides services for “low latency columnar analysis,” enabling rapid processing of data in a column-wise fashion.

Coffea-casa Analysis Facility (AF) services, based on *Dask* and *Jupyter Notebook* technologies, aim to dramatically lower time for analysis and provide an easily-scalable and user-friendly computational environment that will simplify, facilitate, and accelerate the delivery of HEP results.

.. image:: _static/coffea-casa-architecture.png
   :target: _static/coffea-casa-architecture.png
   :alt: Coffea-casa architecture: JupyterHub starts a per-user pod with JupyterLab and a Dask scheduler on Kubernetes; Dask workers run as HTCondor jobs on the Nebraska Tier-2 and read data through a shared XCache; SSH and MCP (pilot) gateways give access from a terminal or an AI assistant
   :width: 100%
   :align: center

The facility runs on a Kubernetes cluster, deployed with the coffea-casa Helm chart. After you log in (CMS IAM for coffea.casa, CILogon for coffea-opendata.casa), JupyterHub starts your own server: a pod with JupyterLab, VS Code and the Dask scheduler of your cluster. The hub also gives the server short-lived tokens for HTCondor and data access and renews them while it runs.

Dask workers run as HTCondor jobs on the Nebraska Tier-2, shared with other users by fair share. They connect back to your scheduler through Traefik and read data through the shared XCache. ServiceX and a Triton inference server are available as shared services. As a pilot, an MCP gateway lets AI assistants (MCP clients such as Claude Code) work with your notebooks, HTCondor jobs and Rucio under your own identity.

.. image:: _static/coffea-casa-resources.png
   :target: _static/coffea-casa-resources.png
   :alt: Resources for each user: a server with 2 to 4 CPU cores, 5 to 8 GB of memory, a 30 GiB home and an optional GPU, and an adaptive Dask cluster of 1 to 50 HTCondor workers with 1 core and 3 GiB each
   :width: 100%
   :align: center

The numbers are the defaults at coffea.casa; image profiles and the Dask sidebar settings can change them.

.. note::

    **Coffea-casa** is a prototype and is currently in active development: if you had noticed a bug or would like to leave us feedback,
    we invite you to open an issue directly on GitHub: <https://github.com/CoffeaTeam/coffea-casa/issues>


.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: Getting Started

   Why Dask? <https://docs.dask.org/en/latest/why.html>
   Dask-jobqueue introduction <https://jobqueue.dask.org/en/latest/howitworks.html>
   Dask-labextention introduction <https://pypi.org/project/dask-labextension/>
   Coffea Documentation <https://coffea-hep.readthedocs.io>


.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: How To Use Coffea-casa

   cc_user.rst
   cc_user_ssl.rst
   cc_packages.rst
   cc_pocketcoffea.rst
   cc_tools.rst
   cc_metrics.rst
   cc_condor.rst
   cc_taskvine.rst
   cc_triton.rst
   cc_issues.rst

.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: Gallery of Coffea-casa Examples

   Coffea-Casa Template <gallery/coffea-casa-template>
   Single Top-Higgs Production (tHq) Analysis Tutorial <gallery/analysis_tutorial>
   Single Top-Higgs Production (tHq) Analysis <gallery/analysis-casa>
   ADL Benchmark 1 <gallery/example1>
   ADL Benchmark 2 <gallery/example2>
   ADL Benchmark 3 <gallery/example3>
   ADL Benchmark 4 <gallery/example4>
   ADL Benchmark 5 <gallery/example5>
   ADL Benchmark 6 <gallery/example6>
   ADL Benchmark 7 <gallery/example7>
   ADL Benchmark 8 <gallery/example8>
   Z-Peak Example <gallery/zpeak_example>
   Columnar Analysis with Coffea (AGC Tools 2022) <gallery/coffea_analysis>
   Coffea + Dask + ServiceX Example <gallery/ttbar_HT>


.. toctree::
  :maxdepth: 1
  :hidden:
  :caption: Deeper Look Into Coffea-Casa Internals

  cc_setup.rst
  cc_configuration.rst


.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: Deploying Coffea-Casa at K8s Cluster

   cc_deployment.rst
   cc_local_deployment.rst


.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: Detailed Information on Coffea-Casa

   cc_api.rst


.. toctree::
   :maxdepth: 1
   :hidden:
   :caption: Support & Help

   cc_support.rst
