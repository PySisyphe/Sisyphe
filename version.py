"""
External packages/modules
-------------------------
"""

import sys

from os.path import isfile
from os.path import join
from os.path import dirname
from os.path import exists
from os.path import abspath

# < Revision 17/12/2026
# from binascii import unhexlify
# from Sisyphe.lib.mega.mega import Mega
# Revision 17/12/2026 >

from datetime import date

import ssl

from xml.dom import minidom

__author__ = 'Lotterie J.-A.'
__email__ = 'pysisyphe@gmail.com'
# __version__ = "0.9.1"   # 01/07/2025
# __version__ = "0.18.9"  # 01/09/2029
# __version__ = "0.20.16" # 01-11-2025
# __version__ = "0.21.08" # 18-11-2025
# __version__ = "0.22.11" # 05-12-2025
# __version__ = "0.24.14" # 12-01-2026
# __version__ = "0.25.04" # 20-01-2026
# __version__ = "0.76.26" # 30-01-2026
# __version__ = "0.78.08" # 01-02-2026
# __version__ = "0.80.15" # 20-02-2026
# __version__ = "0.81.22" # 10-03-2026
# __version__ = "0.87.08" # 20-04-2026
# __version__ = "0.87.12" # 30-04-2026
# __version__ = "0.92.10" # 30-05-2026
# __version__ = "0.96.24" # 20-06-2026
# __version__ = "0.99.16" # 20-07-2026
# __version__ = "1.01.14" # 01-09-2026
# __version__ = "1.16.08" # 20-12-2026
__version__ = "1.18.06"   # 20-01-2027
__build__ = '20270120'

# < Revision 17/12/2026
# _V = b'70797369737970686540676d61696c2e636f6d'
# Revision 17/12/2026 >

"""
Functions
~~~~~~~~~

    - getMajorVersion
    - getMinorVersion
    - getPatchVersion
    - getVersion
    - getVersionAsList
    - getVersionAsDict
    - getVersionAsTuple
    - getBuildDate
    - getBuildDateAsStr
    - isOlderThan
    - isNewerThan
    - isCurrentVersion
    - getVersionFromHost
    - isUpToDateVersion
    - getVersionHistoryFromHost
    - getUrlsToUpdate
    - initSSL
    - testSSL
    - enableSystemTruststore
    - enableBundledCertifi
       
Creation: 04/11/2023
Last revision: 16/06/2026
"""


def getMajorVersion() -> int:
    """
    Get the major version of PySisyphe.

    Returns
    -------
    int
    """
    return int(__version__.split('.')[0])


def getMinorVersion() -> int:
    """
    Get the minor version of PySisyphe.

    Returns
    -------
    int
    """
    return int(__version__.split('.')[1])


def getPatchVersion() -> int:
    """
    Get the patch version of PySisyphe.

    Returns
    -------
    int
    """
    return int(__version__.split('.')[2])


def getVersion() -> str:
    """
    Get the PySisyphe version (major.minor.patch) as a str.

    Returns
    -------
    str
    """
    return __version__


def getVersionAsList() -> list[int]:
    """
    Get the PySisyphe version (major.minor.patch) as a list.

    Returns
    -------
    list[int]
        0 major, 1 minor, 2 patch
    """
    return [int(v) for v in __version__.split('.')]


def getVersionAsDict() -> dict[str, int]:
    """
    Get the PySisyphe version (major.minor.patch) as a dict.

    Returns
    -------
    dict[str, int]
        keys 'major', 'minor', 'patch'
    """
    r = dict()
    v = __version__.split('.')
    r['major'] = int(v[0])
    r['minor'] = int(v[1])
    r['patch'] = int(v[2])
    return r


# < Revision 27/01/2026
# add getVersionAsTuple function
def getVersionAsTuple() -> tuple[int, int, int]:
    """
    Get the PySisyphe version (major.minor.patch) as a tuple.

    Returns
    -------
    tuple[int, int, int]
        0 major, 1 minor, 2 patch
    """
    v = __version__.split('.')
    return int(v[0]), int(v[1]), int(v[2])
# Revision 27/01/2026 >


# < Revision 27/01/2026
# add getBuildDate function
def getBuildDate() -> date:
    """
    Get the PySisyphe build date of the current version.

    Returns
    -------
    date
    """
    return date(int(__build__[0:4]), int(__build__[4:6]), int(__build__[6:8]))
# Revision 27/01/2026 >


# < Revision 27/01/2026
def getBuildDateAsStr(f: str = '%Y-%m-%d') -> str:
    """
    Get the PySisyphe build date of the current version as a str.

    Parameters
    ----------
    f : str (optional)
        date format, default = '%Y-%m-%d'

    Returns
    -------
    str
    """
    d = getBuildDate()
    return d.strftime(f)
# Revision 27/01/2026 >


# < Revision 23/04/2026
# add current parameter
def isOlderThan(version: str | list[int] | dict[str, int],
                current: str | list[int] | dict[str, int] | None = None) -> bool:
    """
    Checks whether the version specified as the first parameter (version) is older than the one specified as the second
    parameter (current).

    Parameters
    ----------
    version : str | list[int] | dict[str, int]
        version to test
    current : str | list[int] | dict[str, int]
        reference version

    Returns
    -------
    bool
        True if version is older than current
    """
    if isinstance(version, str): version = [int(v) for v in version.split('.')]
    elif isinstance(version, dict): version = [version['major'], version['minor'], version['patch']]
    if isinstance(version, list):
        # < Revision 23/04/2026
        # current = getVersionAsList()
        if current is None: current = getVersionAsList()
        else:
            if isinstance(current, str): current = [int(v) for v in current.split('.')]
            elif isinstance(current, dict): current = [current['major'], current['minor'], current['patch']]
            elif not isinstance(current, list):
                # noinspection unreachable-code
                pass
            else: raise TypeError('Invalid curent parameter type {}.'.format(type(current)))
        # Revision 23/04/2026 >
        if current[0] < version[0]: return True
        elif current[0] == version[0]:
            if current[1] < version[1]: return True
            elif current[1] == version[1]:
                if current[2] < version[2]: return True
        return False
    else: raise TypeError('Invalid version parameter type {}.'.format(type(version)))
# Revision 23/04/2026 >


# < Revision 23/04/2026
# add current parameter
def isNewerThan(version: str | list[int] | dict[str, int],
                current: str | list[int] | dict[str, int] | None = None) -> bool:
    """
    Checks whether the version specified as the first parameter (version) is newer than the one specified as the second
    parameter (current).

    Parameters
    ----------
    version : str | list[int] | dict[str, int]
        version to test
    current : str | list[int] | dict[str, int]
        reference version

    Returns
    -------
    bool
        True if version is newer than current
    """
    if isinstance(version, str): version = [int(v) for v in version.split('.')]
    elif isinstance(version, dict): version = [version['major'], version['minor'], version['patch']]
    if isinstance(version, list):
        # < Revision 23/04/2026
        # current = getVersionAsList()
        if current is None: current = getVersionAsList()
        else:
            if isinstance(current, str): current = [int(v) for v in current.split('.')]
            elif isinstance(current, dict): current = [current['major'], current['minor'], current['patch']]
            elif not isinstance(current, list):
                # noinspection unreachable-code
                pass
            else: raise TypeError('Invalid current parameter type {}.'.format(type(current)))
        # Revision 23/04/2026 >
        if current[0] > version[0]: return True
        elif current[0] == version[0]:
            if current[1] > version[1]: return True
            elif current[1] == version[1]:
                # < Revision 27/11/2025
                # if current[2] < version[2]: return True
                if current[2] > version[2]: return True
                # Revision 27/11/2025 >
        return False
    else: raise TypeError('Invalid version parameter type {}.'.format(type(version)))
# Revision 23/04/2026 >


def isCurrentVersion(version: str | list[int] | dict[str, int]) -> bool:
    """
    Check if the parameter version is the current one.

    Parameters
    ----------
    version : str | list[int] | dict[str, int]

    Returns
    -------
    bool
    """
    if isinstance(version, list): version = '.'.join([str(v) for v in version])
    elif isinstance(version, dict): version = '.'.join([str(version[v]) for v in ('major', 'minor', 'patch')])
    if isinstance(version, str): return version == __version__
    else: raise TypeError('Invalid parameter type {}.'.format(type(version)))


def getVersionFromHost() -> tuple[str, str]:
    """
    Get the update's version.

    Returns
    -------
    list[str]
    """
    # < Revision 17/12/2026
    # Connect to host as anonymous & Download host.xml
    # mega = Mega()
    # import Sisyphe.settings
    # try:
    #     v1 = unhexlify(_V).decode()
    #     v2 = unhexlify(_V[:18]).decode()
    #     path = dirname(abspath(Sisyphe.settings.__file__))
    #     mega.login(v1, v2)
    #    h = mega.find('host.xml')
    #    filename = str(mega.download(h, dest_path=path))
    # except: filename = ''
    import Sisyphe.settings
    from urllib import request
    try:
        url = 'https://raw.githubusercontent.com/PySisyphe/Sisyphe/main/host.xml'
        filename = join(dirname(abspath(Sisyphe.settings.__file__)), 'host.xml')
        request.urlretrieve(url, filename)
    except: filename = ''
    # Revision 17/12/2026 >
    version = ''
    previous = ''
    if exists(filename):
        doc = minidom.parse(filename)
        root = doc.documentElement
        # noinspection unresolved-references
        if root.nodeName == 'host' and root.getAttribute('version') == '1.0':
            section = doc.getElementsByTagName('version')
            if len(section) > 0:
                section = section[0]
                # < Revision 11/12/2026
                # version = section.getAttribute('current')
                if section.hasAttribute('current'): version = section.getAttribute('current')
                if section.hasAttribute('previous'): previous = section.getAttribute('previous')
                else: previous = version
                # Revision 11/12/2026 >
    return version, previous


def isUpToDateVersion() -> bool:
    """
    Check if the current version is up to date.

    Returns
    -------
    bool
    """
    # < Revision 11/12/2026
    # version = getVersionFromHost()
    version = getVersionFromHost()[0]
    # Revision 11/12/2026 >
    return isCurrentVersion(version)


def initSSL(url: str = "https://python.org") -> bool:
    """
    Configure and validate SSL certificates for urllib and requests inside a frozen PyInstaller environment (macOS,
    Windows, Linux). Must be called BEFORE importing requests.

    Parameters
    ----------
    url : str
        test url

    Returns
    -------
    bool
    """
    # Initial check via urllib
    if testSSL(url): return True
    # first attempt: native OS certificate store (macOS Keychain, Windows CertStore)
    # truststore.inject_into_ssl() patches both ssl (urllib) and urllib3 (requests)
    if enableSystemTruststore() and testSSL(url): return True
    # second attempt: fallback to the bundled certifi CA file inside sys._MEIPASS
    if enableBundledCertifi() and testSSL(url): return True
    return False


def testSSL(url: str) -> bool:
    """
    Check if an HTTPS request fails specifically due to CERTIFICATE_VERIFY_FAILED.

    Parameters
    ----------
    url : str
        test url

    Returns
    -------
    bool
    """
    import urllib.error
    import urllib.request
    try:
        urllib.request.urlopen(url, timeout=5)
        return True
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLCertVerificationError): return False
        return True
    except ssl.SSLCertVerificationError:
        return False


def enableSystemTruststore() -> bool:
    """
    Hook urllib and requests (via urllib3) into the native OS certificate store.
    """
    try:
        import truststore
        truststore.inject_into_ssl()
        return True
    except Exception:
        return False


# noinspection protected-member
def enableBundledCertifi() -> bool:
    """
    Force urllib and requests to use the cacert.pem extracted in sys._MEIPASS.
    """
    ca_bundle = None
    # In a frozen PyInstaller bundle, data files are unpacked to sys._MEIPASS
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        candidate = join(sys._MEIPASS, 'certifi', 'cacert.pem')
        if isfile(candidate): ca_bundle = candidate
    # Fallback to standard certifi location
    if not ca_bundle:
        try:
            import certifi
            ca_bundle = certifi.where()
        except ImportError:
            return False
    if ca_bundle and isfile(ca_bundle):
        from os import environ
        # Environment variables read by urllib and requests
        environ['SSL_CERT_FILE'] = ca_bundle
        environ['REQUESTS_CA_BUNDLE'] = ca_bundle
        # Override the default HTTPS context used by urllib
        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=ca_bundle)
        return True
    return False
