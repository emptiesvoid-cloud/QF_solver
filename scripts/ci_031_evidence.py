"""Verify frozen complementary evidence, preserving original event conclusions."""
from __future__ import annotations
import ast
from functools import lru_cache
import io
import json
import runpy
import xml.etree.ElementTree as ET
import zipfile
import ci_031_checks as checks
import ci_031_composition as composition
from ci_031_contract import digest, require, SCIENCE, TESTS, REPOSITORY, OWNER, ROOT
from ci_031_targeted import PARENT, TREE

PINS = {'52002665546-mitc4': {'artifact_id': 17933258936,
                       'attempt': 1,
                       'conclusion': 'failure',
                       'event': 'workflow_dispatch',
                       'files': {'mitc4/pytest.log': 'ceeb1fc9fd5582b2f8ed7c5672e07cae3e82558cbff35e75840354e18d25c9d7',
                                 'mitc4/supervisor.json': '1013d74de5b6f24cfcf2ad0ebc921870d80d0ee5ef6e49646c729d75552265a6'},
                       'head': '05d92ccb512a9795d87c9e685f733d7b9d854759',
                       'name': 'qf031-incomplete-engineering-031-52002665546-1',
                       'run_id': 52002665546,
                       'sha256': '3baddc4f21b9577a410ad726508f9cd472d51692f00047d1d39819d34e059100',
                       'workflow': '.github/workflows/release-engineering-030.yml'},
 '52002665546-wp14': {'artifact_id': 17932354030,
                      'attempt': 1,
                      'conclusion': 'failure',
                      'event': 'workflow_dispatch',
                      'files': {'admission.json': '5db909c89220abd406f3a3cf11a82c08ca63bdf2d8405e1a093c393b37e9e586',
                                'wp14-junit.xml': '5bd8502ddd45ff94a325ef19e390dc51ffb8e0f8278c0048871239cb0dc55795',
                                'wp14-node-results.jsonl': '52233aba168fe96605292595c0f2a205abc194bc433eab90b86932ea8e90d5c4',
                                'wp14-supervisor.json': 'add2c0896c0cb182204cea9d8dd77e80f1b5410e97f2aba8c1f81689c4d4fa8a'},
                      'head': '05d92ccb512a9795d87c9e685f733d7b9d854759',
                      'name': 'qf031-part-1-52002665546-1',
                      'run_id': 52002665546,
                      'sha256': '40e0bdab7ba7272b2ef7339596db4c900b0b546afeb16ee2b1ff81981c7bb5ba',
                      'workflow': '.github/workflows/release-engineering-030.yml'},
 '52003979789-cli': {'artifact_id': 17933982740,
                     'attempt': 1,
                     'conclusion': 'failure',
                     'event': 'workflow_dispatch',
                     'files': {'proof/admission.json': '7151ecb942dbbf8eed1947b01a8e3b0637ea5e548f88b882cca7daa6761407ad',
                               'proof/cli-pytest.log': 'dbc045cf18324ed52a90b2c696e83528dd39fb2467e5eee983e3b43b7b80d36d',
                               'proof/cli-supervisor.json': '787012d3f1f359744b35c98b9b5d25df4ce982ed81b64975487e1948442d6bdd'},
                     'head': '15f24ad291f884b9a95050d899162cef3a30f1dc',
                     'name': 'qf031-remaining-52003979789-1',
                     'run_id': 52003979789,
                     'sha256': '6f812829b2e29792271e55422ebd0d4c1eb4d844be6554662e2bc679308856c3',
                     'workflow': '.github/workflows/release-engineering-030.yml'},
 '52004938752-docs': {'artifact_id': 17934033923,
                      'attempt': 1,
                      'conclusion': 'success',
                      'event': 'workflow_dispatch',
                      'files': {'proof/admission.json': '20e31e9d089081ed54a6d11fdb5215ebc1bba77e36ab7a44af64430b73fd9d5c',
                                'proof/documentation-junit.xml': 'a10fbccffd94281233cd1917c660366a9ba33c8873719c0145ca9f3f3c9ad9c8',
                                'proof/documentation-node-results.jsonl': 'f5e2a9a2248b17a5f553e53aa951dbe82b39fe85b61a28cfbac2dcd7ec32a8cf',
                                'proof/documentation-supervisor.json': '8e0e78192ca3c86278f26fe497c8456f94cc5bc99cc10574e459aea54ec92187'},
                      'head': '493b48c3363439b825338c773ac2d5d3058dc1d8',
                      'name': 'qf031-doc-only-52004938752-1',
                      'run_id': 52004938752,
                      'sha256': '36a9a794690988535fdbc1bcdb967bcbd5d473ccef1789337034a02aab985180',
                      'workflow': '.github/workflows/release-engineering-030.yml'},
 '52048707377-mesh': {'artifact_id': 17951507189,
                      'attempt': 1,
                      'conclusion': 'failure',
                      'event': 'workflow_dispatch',
                      'files': {'admission.json': 'b45d0bb023471a8d298cb3cdc46f61a216aacd21ccb030238ce0f61f8b6adf4c',
                                'harmonic/audit.json': '7649613f78b2dad36c9d15e0798b72074d6f2cc5ce63ab813dc5eb12e0adab43',
                                'harmonic/junit.xml': '61e39b59da80cf8ca9cc6b6bed0919bc185d7421d40441a35056b7429ae8e911',
                                'harmonic/node-results.jsonl': '521c1002a6b3d6c9d304405005fe9fa2c561f062c2b187d11bf7786ee0b86bc9',
                                'harmonic/supervisor.json': 'd8d0b4eb2fc0b42fb673fc739ba0c38ede1626a6a0735b6d46935a9097beecf6',
                                'mesh01/audit.json': 'aa47bc0cbea2d8067f280f4a5139fe3edea77c4e471cb249342a23c94c319072',
                                'mesh01/junit.xml': 'c0f744c00f7f3e2bb1ae994c30f391c61614381b00d2205bdede921682ff9d72',
                                'mesh01/node-results.jsonl': '69306982a8a7e63cccecaefc5b7f78bf7fcf30406e78724358b8d68d56deb013',
                                'mesh01/supervisor.json': '0cddc24a0ea8003b7b13644428a681b0a85681bf53390f24d56726fd2d0bf873',
                                'mesh02/audit.json': '318ffa3f174433462b6ca3bd7f154415f307a523aba955b73ea0f15b84a21aaa',
                                'mesh02/junit.xml': 'dcb2c602755fdf1e99d6c98c694914282130d6120fbf70e47d5ec41f676a8629',
                                'mesh02/node-results.jsonl': 'beb90050a7f72a922bb41ce69fcb11a44fac402e3babd0ea1d19b0ef4e8b41c7',
                                'mesh02/supervisor.json': 'f8a3ed16377b335628a1357933bfc982b7b164bb6aabf1a8f4bb7f1ee8f3ebe3',
                                'mesh03/audit.json': '794f43668e998fa4368561081fc08c59a535ab90ab3bf89f2d6dc60637c3ed6d',
                                'mesh03/junit.xml': '1709a98943d237d9ce54bc00f9abf982489cdf86bd51cfa8ff55c8ec7167802c',
                                'mesh03/node-results.jsonl': 'fec8406302283e0e791c80ba33cc9d650ff52e2b31aa80099117ab2fa68b048e',
                                'mesh03/supervisor.json': '2183325424488ed995cd4cd326af13835c32fd442f4d67a96f36e44f48fe5113',
                                'mesh04/audit.json': '00ab0cc6018511a7781fbf7ff49683f0e37c3968195e0ba7bc4c7519cc7441f4',
                                'mesh04/junit.xml': '3acf2db9f038802f529317ca2232e46cd17173868866551cd7e7cab9635ae883',
                                'mesh04/node-results.jsonl': '3c5f74824887d3fe315d7d8ce229e870839db7a8fed08f5e7daa9df1c309fb9d',
                                'mesh04/supervisor.json': '7a3179a6ec2502db7bc1c1b52c08cb1f9489df0812114c1c740ee64fe2cbe9e3',
                                'mesh05/audit.json': 'aa4dec1743d0f98ff35ebd4ec629b484f0924914ff997a0fd13ca5fc901efc9d',
                                'mesh05/junit.xml': 'c237afa3cd82d2039a5ea6318be1cdff6327a9de17bc83153a47f92c0fd5276b',
                                'mesh05/node-results.jsonl': '51c33f68a6b197423e9cf39191537aa3d7f41c9cc532994abbdcb6fc1c855679',
                                'mesh05/supervisor.json': '38acf44cf3ebddd3350e21f3c7ab6daaffe8d42cd8f7d6d8cf9dce440e896e41',
                                'mesh06/audit.json': '8e0fd4b378d42e0be5eb6432175065c8e671b06492dbbc3e945db0a51354c55c',
                                'mesh06/junit.xml': '32de1a3274fd7bc61db129652d827d52e91f6054610e8544ade8fc28a1edf181',
                                'mesh06/node-results.jsonl': 'a1e91b2d317228bfe696d6627f4dd0c08a8e26358b188599d1bf26fd60d2980b',
                                'mesh06/supervisor.json': '4e45d0a3ded465707bb3cab46873c45d9c33394980d63608b1481cbde506a3a2',
                                'mesh07/audit.json': '4e4ef40a89d95f7cf031068638e63c7e2f7c29396d0f6e052f0bba6098fd7da8',
                                'mesh07/junit.xml': 'f75ed3854ef5cfd585336c50348002ef44d610c2414788f4bc062180e7cfd89c',
                                'mesh07/node-results.jsonl': '261d940511491ab0c6c23c1026eaf5c7f0164efaf8afaca92234bf4f53fc04a2',
                                'mesh07/supervisor.json': 'a1081a6786a5e3cb31c4216f13aa674b6477ccfce214a7747cd6b89f99849582',
                                'mesh08/audit.json': '80eb947082b2e7f99333634c85681dde330ba48f998f446706c5072d989fafab',
                                'mesh08/junit.xml': 'f8dae4e4a77f64b92d68fa2bfbe5a4e6f72df2c963ea68f0bf2e88ce7516e29c',
                                'mesh08/node-results.jsonl': 'c4b9cd4094cc1c3f9a4a383f1007fca0bed843ae3a2ba894fe21c8fdbee34854',
                                'mesh08/supervisor.json': 'd60fced86f6afdeedf9827c37073fd1de35de06a540fc4388076d429bcf17e9f',
                                'mesh09/audit.json': '45ab7b1b63d8dad2cdf56907741a952a63e7cf318d693fdb800c10d9474e8fce',
                                'mesh09/junit.xml': '49e338d8768ce4252a5d948faa4a840bfcd0eebdf2b84032bacd71899663b9c1',
                                'mesh09/node-results.jsonl': '42597597e5bbeadf2010fa574cec157343abc123d7839e5080053c32e923dfa3',
                                'mesh09/supervisor.json': 'aea6a81f7a415f8499f818b8215aee979f36949f828e7471ecbc3d56d67c6da5',
                                'mesh10/audit.json': '621484170440e961e8fe50192bb6b226002a71ed05015416a0eba52f09fa1e85',
                                'mesh10/junit.xml': '3ced62d86509f10e64d9093bf9fb17b6f9c585696238eb3815bd97a46fb067ae',
                                'mesh10/node-results.jsonl': 'b58d7db3ad3af87902dc6507ccfc9986f923ca5a3c25d6eee07e63a3fe569166',
                                'mesh10/supervisor.json': '9a0da93af2578f71cfe9f40cc6ff68e317a159f0b19c868b5e20d2b54cbd6f5b',
                                'mesh11/audit.json': 'b98138b91346af37dff6941513a5c62d4887f8109b9a80593ff803a23fab7548',
                                'mesh11/junit.xml': '8e2913d80417170c2ca40a67e18f31ae678148a85ebc688122de08498ce5c7d2',
                                'mesh11/node-results.jsonl': '7d0998e617b2f7223793859a8ae21796cd14ed0094618165ec7043eb435c5b55',
                                'mesh11/supervisor.json': 'e7ea1f07e2e45728d7ef662c33655d9e4491e155b457486069300d8de3d6e9fc',
                                'mesh12/audit.json': '3a82f33585b42aa0b1a5cbb355fb2f6c37be1f09495611e34d15467974b07580',
                                'mesh12/junit.xml': 'fa8ca7451fa76c8937d2f48362f52320d349eb3b0604fdc9b45a03dbcd59d2c9',
                                'mesh12/node-results.jsonl': '2e3070f8177c9b147e90498fa2697453966578983a5cfe7ec82a5c5ca15b2d03',
                                'mesh12/supervisor.json': '6c5cece82ee5e0b3e96a4c1aecd8ad9af43223983ba65b2f5deaeb74ad3edf1a',
                                'navier/audit.json': '6b46528f5632fdfd5206ec570af335962c6a434b48e313c1363741dce99c3da3',
                                'navier/junit.xml': '7405a182039043d64fcd6b0b397744e25d084eea48c1d617d24f14236f94ec9b',
                                'navier/node-results.jsonl': '5a134b1e856911f6bcea5f1bedff6636611c8a28a2b6e98fbcb9320f0193ec4c',
                                'navier/supervisor.json': '8510bfb730abce0cfe9624b376152580b408d024eafcb0ebe51a893176490c88',
                                'oracle/audit.json': '2a0285c1a27d65f3cc1d8bbfd27db8f0acbe17c8da68e91534461d85380bd802',
                                'oracle/junit.xml': '5d7a785265f0e6080e5d4fc9a2dce01484b46babca1195ca984f9e1c068b11ee',
                                'oracle/node-results.jsonl': '2ee5f47b9bdb3cce7f63267263f28f85c7d29d3f3ac293810d3208e8f55e3fa2',
                                'oracle/supervisor.json': 'c37020bebdaceb1480bff65eec0f94eafa9ba92d5090be1558f7384871ddc5e5',
                                'rbe2/audit.json': '5da5c20c30047b378f02b9fd4743dd6d269661c14a89e289185a190b4bad00c3',
                                'rbe2/junit.xml': 'b33a985279d27bb8a88f7629bfd8b7e229d283799553ba2adda86c2257340753',
                                'rbe2/node-results.jsonl': '08c233f5f215c08e58cb3718841655666456e93c3975804b612bacc7807fcf94',
                                'rbe2/supervisor.json': 'a85be466e479837b62a0f2166b959d6dc99544508256ce62c994bbba2e93a51d'},
                      'head': '581fd0ce860df3aa8728be7246999e8c563864b2',
                      'name': 'qf031-targeted-52048707377-1',
                      'run_id': 52048707377,
                      'sha256': '58570cfeec82eff70fa890b3aecca5ab5b04c59c9488bce8f2d5a95c231d3657',
                      'workflow': '.github/workflows/release-engineering-030.yml'},
 '52049955662-fix': {'artifact_id': 17951898926,
                     'attempt': 1,
                     'conclusion': 'failure',
                     'event': 'workflow_dispatch',
                     'files': {'admission.json': '1d509a124ce3d95b81c819a6dda5d6c9ba32e3ded13250d339807d918daa88b7',
                               'harmonic/audit.json': '79d71b794f35ab99a5752aa361978c904676b1295e412bb1897de397275539ea',
                               'harmonic/junit.xml': 'bf43c99db0e3e8edcd44dcbc73eafa25a548c9c60c40ba4ad54234fa42ad644b',
                               'harmonic/node-results.jsonl': '44bee2c0c8bcb9308412802d913cc2697a286c8caca480b2e2d2dd1a335baf77',
                               'harmonic/supervisor.json': '5d4d3bebcfad63f6adb45defea626289ebd63316d553b3a4d7795fbf1eb8b115',
                               'mesh02/audit.json': '5221d637cab763907816f8e515b96ec8d2bd9318339f9d13269eae81b8a4a7d0',
                               'mesh02/junit.xml': '8b13b49b6d336904cd5486cf78da799a9c42fe699a9284a7273e17a8ec77fa92',
                               'mesh02/node-results.jsonl': '583c00f4c57069df9f042952d2575d66f438245c7df01f7197f17fba0b570637',
                               'mesh02/supervisor.json': 'db97f38c56dd76cb6345b93c004cf3e268bd2585329d9b98b9db7421c69ebdf3',
                               'mesh12/audit.json': '3a08eeb1754cc9837431a870982b9eeee0b11629956721a6bc90e9fe2a16b6ca',
                               'mesh12/junit.xml': '2def3bddded0890b8cc6899a146d4af6db1b8e911cd5b262d5abbc9793387568',
                               'mesh12/node-results.jsonl': '73e54aa6462b7ce36eed30c13b0b80bb4fce5a43c0c10d5366c153df706140d8',
                               'mesh12/supervisor.json': '7903a6270283a60ee2e9c602a15afaf08e95515618241e925f01e694e3ecab54',
                               'navier/audit.json': '0323aa0c9ffef3ee9a263176fd2fc316282c71a83d5a0432b2668eae05117db3',
                               'navier/junit.xml': '9cd5ed3c782536f1e9f75c1380820e7e7b6b1ae3b34b2d4947cc5112dbda0115',
                               'navier/node-results.jsonl': '7c40184c6579cca01b5c1efc1268271687da87aebfb3592a1ed5639a61019f15',
                               'navier/supervisor.json': 'f043637fabf8ad0087ded2b11d88ed19cb751f38c5158658d648f14073d0a3b5',
                               'oracle/audit.json': '77dafb398669fb9bd009194f45d1f292823b2f465ef4ff902a366c582e6a5887',
                               'oracle/junit.xml': '478d17b32e801e17f987aa6e690ff1211bf75bfb73861c985250723bc976e86f',
                               'oracle/node-results.jsonl': '1bdd5ca7413286789015a9dd52b1cea34e8ef638096f03f5dadcc3b171294234',
                               'oracle/supervisor.json': 'e7239682a9b27009d7e52354b70f131f8a253b01c4ad74b846fbad4456258d99',
                               'rbe2/audit.json': 'b1e97c3a9a968f34fc948e659b8e3a5dee8f2be117b0b5c0c0978b00827f79d5',
                               'rbe2/junit.xml': '78815ac16f85819608bfae0eff6d8aad035b35ac18962b38efd2d1940a5f8557',
                               'rbe2/node-results.jsonl': '67d3a14d68fd1ee15140d9e33f44ba68767d8ae5c8bbed1d221c2296dd8de6b6',
                               'rbe2/supervisor.json': '4b769a4239898b8fbbfa4e513df95c40a335b36a7b1b1a493d993f9c2b5ca20e'},
                     'head': '28a631205d2201aeb69f3d955339f8e44d13e955',
                     'name': 'qf031-targeted-52049955662-1',
                     'run_id': 52049955662,
                     'sha256': 'f8e33895006d2c2c5a29821d71c2ebbebdd0fc2a7281a8c66e9b851fe435e539',
                     'workflow': '.github/workflows/release-engineering-030.yml'},
 '52050688092-navier': {'artifact_id': 17951299401,
                        'attempt': 1,
                        'conclusion': 'success',
                        'event': 'workflow_dispatch',
                        'files': {'admission.json': 'd4c45fd4b2039d5b99ba6c5cf070d0f19606baa2a550c97e2417f4c40717c70f',
                                  'navier/audit.json': '035e781389e7f6a68a25f7cfaad66ea0d5ea19c931098af3dc067df32a68cb78',
                                  'navier/junit.xml': '2b9ca1878e2434e517bdf1369251fe71c897cdad2a3dbc96601454d49c954306',
                                  'navier/node-results.jsonl': '0d0e66684805234d8cba7cf1c32178a649d51de0548d2f88ed4ef025fc0fb27d',
                                  'navier/supervisor.json': '2891eee5a30591aaa5913c49b0543c04af63ec543a9c09974e23ac48543cf5ab'},
                        'head': '414ddf2e626e82b3509fcb77b62a374a9bec0c93',
                        'name': 'qf031-targeted-52050688092-1',
                        'run_id': 52050688092,
                        'sha256': 'af8744d4f39b26f492662569d65a694e1f99c1aecd1234ae01c131b788a3b748',
                        'workflow': '.github/workflows/release-engineering-030.yml'},
 '52053940645-named': {'artifact_id': 17953527822,
                       'attempt': 1,
                       'conclusion': 'failure',
                       'event': 'workflow_dispatch',
                       'files': {'admission.json': '9873b60c1d6b85663bcfdf6947b6d1b78e6c6b1935f6a05afb4c50a11c973a6f',
                                 'mesh02/audit.json': 'f45ab40f43d7b15be9ff50e9029ef0d183c59b338e567df57477d24db9d1f957',
                                 'mesh02/junit.xml': '07cef0c451ec5a8b5465a5f4fc20ea755dfff32c54ca70075375ab984ffc262f',
                                 'mesh02/node-results.jsonl': 'cf49e49288888f5ef3f4bb42583f433850e55be35ca6c8aa713c9aae1b999259',
                                 'mesh02/supervisor.json': 'e657625e48e3fb3b39bedcabd30ff17cb65d137ab0a0d4c09e826bfd4c83eb32',
                                 'mesh12/audit.json': 'b650cc459bd37621bfdf5b43d4ee03dfbd0d1625d682d249ddf3813a5dd42776',
                                 'mesh12/junit.xml': '498f952dd4710a1a07c189d5032cf3723a0ff1311ba00acbd9a54d7deea288ff',
                                 'mesh12/node-results.jsonl': 'ea1bef3e8efd8b38b931a5836c2e6c62e382762e80778fb4d08bd7841799b23a',
                                 'mesh12/supervisor.json': '96b09c585cecbd7392487e9d893ba1d8390c6230103d038cff9c317eaf718f5a',
                                 'missing56/audit.json': 'd728f2f7c624a4d08f2cddd0ff6ea67106ae38f8a39b627c3838956a7448fac4',
                                 'missing56/junit.xml': '98b3fea8abd8345603ccd83962ecbc757f5b62163d840b8b12458a636b1a8e48',
                                 'missing56/node-results.jsonl': '915674b618feeb1a601293d1da33817a49f91c510255a765e1c8e76b725cc820',
                                 'missing56/supervisor.json': '71d6ddcb706c8a635b42aa7a917636d240a542cf8b759f134926f32864bf057e',
                                 'software/audit.json': 'a61561bafd47f0d7a987af31a3648402beb4c773c3bb7cf3d24b78dd3b341fad',
                                 'software/junit.xml': 'c8da84b24a10782748bcd87b7fa55fed522ec5deca530dadf2e9c1934fd0d6d5',
                                 'software/node-results.jsonl': 'ac807e6dbe16b55fe4ed78fea04ac39bfc2de79eca9804d317226685e95ee9b1',
                                 'software/supervisor.json': '8df4159d88d47cb5d6044c6cbf14efcce9a79821786e2405a736620d37b5ce8d'},
                       'head': '7179b9c4f68c29e58ac9c75cd467972abf289498',
                       'name': 'qf031-targeted-52053940645-1',
                       'run_id': 52053940645,
                       'sha256': '85f22250720dd51923efa5fc6ca57462738ae028b325774d514d889dff048325',
                       'workflow': '.github/workflows/release-engineering-030.yml'},
 '52055520113-commands': {'artifact_id': 17954426812,
                          'attempt': 1,
                          'conclusion': 'success',
                          'event': 'workflow_dispatch',
                          'files': {'admission.json': 'ac1e936d1b0455e22f641958314b6a73c3933053e8c6a8e9b4ab48c465f028bc',
                                    'mesh02/audit.json': '68571331a0e67247e6d5c52769a5f48403cd8f4b38531b1921b0c8633b3cad35',
                                    'mesh02/junit.xml': '4c6409fc6d50458cafeeb69c62c6f7c7c008f9e1162409ab2064376442bdae83',
                                    'mesh02/node-results.jsonl': 'b1137c795a8bf00550c9c45ce90be3a2a5e8222958e4784c0372f2c7846043ae',
                                    'mesh02/supervisor.json': 'd7c4ea810e784bb6dd248c573a3d43ef337db90647bc55d4051e1fe7dc499997',
                                    'mesh12/audit.json': 'a0a23bbcbfb94cc1b77923bdec6abbd6e61578435c9009abc974cfd24ab21a86',
                                    'mesh12/junit.xml': '049727f706816d42515f39b526a31a863757c6555cfbe1c055d5861350be1dea',
                                    'mesh12/node-results.jsonl': 'c501e588b7163a9717f59468cdabef933a4edbc50b90d5b38e428c70429e864e',
                                    'mesh12/supervisor.json': 'cb27c7ce477169b2dcf03672acbb00af0833f273432cf40f9163cff0ee05af61',
                                    'software/audit.json': '5ad0fe00b174454afd3eb168b765deffc6d139cf342bafcd357eda10c07ce2cf',
                                    'software/junit.xml': '1a99263542d963ee7a5d9def80871b9d08aae087c1d5e32787f26fdb0a198ed6',
                                    'software/node-results.jsonl': '69348fe6227e260f2dc264e7d064a26de63a95796020f317698cba8a84c70194',
                                    'software/supervisor.json': '3b2ece1a19994fe8c497739c8bde4946c34eca9d947c3de411c0585ebc9bc2a6'},
                          'head': '7331cc3d2933c6a964388ecc1c0ad61c5af6d786',
                          'name': 'qf031-targeted-52055520113-1',
                          'run_id': 52055520113,
                          'sha256': '78aa5c9801333adfb3508a318c4b5c034a9678d8411ff72f1d0233983badd5c4',
                          'workflow': '.github/workflows/release-engineering-030.yml'}}
FAST = {'artifact_id': 17954042035, 'attempt': 1, 'event': 'pull_request', 'head': '7331cc3d2933c6a964388ecc1c0ad61c5af6d786', 'merge_sha': '06bc911e742c52166e0845947a5c985645f10780', 'name': 'qf-031-fast-receipt-52055437137-1', 'run_id': 52055437137, 'sha256': 'e9d96f87db90a7f482bf66c16dc89bc0833fcde7ab0f3045b7aeff89a486eb33', 'workflow': '.github/workflows/qf-031-fast.yml'}

def authenticate(spec):
    rid = spec['run_id']
    run = checks.get(f'actions/runs/{rid}')
    require(run['head_sha'] == spec['head'] and run['run_attempt'] == 1
            and run['event'] == spec['event'] and run['path'] == spec['workflow']
            and run['status'] == 'completed' and run['conclusion'] == spec['conclusion']
            and run['actor']['login'] == run['triggering_actor']['login'] == OWNER
            and run['repository']['full_name'] == run['head_repository']['full_name'] == REPOSITORY,
            'historical event identity')
    jobs = checks.get(f'actions/runs/{rid}/attempts/1/jobs?per_page=100')
    require(jobs['total_count'] == len(jobs['jobs']), 'truncated jobs')
    suite = checks.get(f"check-suites/{run['check_suite_id']}/check-runs?filter=all&per_page=100")
    require(suite['total_count'] == len(suite['check_runs']), 'truncated checks')
    verify = runpy.run_path(str(ROOT / '.github/gov-030/verify.py'))['verify_check_runs']
    for job in jobs['jobs']:
        if job['conclusion'] == 'skipped':
            continue
        require(job['run_id'] == rid and job['run_attempt'] == 1 and job['head_sha'] == spec['head'],
                'wrong job identity')
        if job['conclusion'] == 'success':
            verify([job], suite['check_runs'], {'id':15368,'slug':'github-actions'}, run['check_suite_id'],
                   spec['head'], 'https://api.github.com/repos/'+REPOSITORY, '')
        else:
            url = job['check_run_url']
            prefix = 'https://api.github.com/repos/'+REPOSITORY+'/check-runs/'
            require(url.startswith(prefix) and url[len(prefix):].isdecimal(), 'check URL')
            match, = [c for c in suite['check_runs'] if c['id'] == int(url[len(prefix):])]
            require(match['name'] == job['name'] and match['head_sha'] == spec['head']
                    and match['check_suite']['id'] == run['check_suite_id']
                    and match['app']['id'] == 15368 and match['app']['slug'] == 'github-actions'
                    and match['status'] == 'completed' and match['conclusion'] == job['conclusion'],
                    'failed check identity')

    meta = checks.get(f"actions/artifacts/{spec['artifact_id']}")
    require(not meta['expired'] and meta['workflow_run']['id'] == rid
            and meta['workflow_run']['head_sha'] == spec['head'] and meta['name'] == spec['name']
            and meta['digest'] == 'sha256:'+spec['sha256'] and 0 < meta['size_in_bytes'] <= 96*1024**2,
            'historical artifact identity')
    raw = checks.api(f"actions/artifacts/{spec['artifact_id']}/zip")
    require(len(raw) == meta['size_in_bytes'] and digest(raw) == spec['sha256'], 'historical artifact digest')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and sum(i.file_size for i in z.infolist()) <= 128*1024**2
                and all((i.external_attr >> 16 & 0o170000) != 0o120000 for i in z.infolist()), 'unsafe archive')
        files = {n:z.read(n) for n in spec['files']}
    require(all(digest(files[n]) == v for n,v in spec['files'].items()), 'historical member digest')
    return files

def group(files, prefix, nodes, cap=None):
    rows = [json.loads(line) for line in files[prefix+'node-results.jsonl'].splitlines()]
    require(len(rows) == len(nodes) == len(set(nodes)) and {r['nodeid'] for r in rows} == set(nodes),
            'historical selection')
    require(all(r['outcome'] == 'PASS' and 0 <= r['seconds'] < 1000 for r in rows), 'historical outcome')
    supervisor = json.loads(files[prefix+'supervisor.json'])
    require(supervisor['exit_code'] == 0 and not supervisor['timed_out']
            and not supervisor['scratch_exhausted'] and not supervisor['violation']
            and not supervisor['artifact_budget_exceeded'], 'historical supervision')
    tests = list(ET.fromstring(files[prefix+'junit.xml']).iter('testcase'))
    require(len(tests) == len(nodes) and all(not any(t.find(tag) is not None
            for tag in ('error','failure','skipped')) for t in tests), 'historical junit')
    if cap is not None:
        composition.validate_supervisor(cap, supervisor, expected_exit=0)



def verify():
    """Return a deterministic public summary after live verification."""
    p = composition.plan()
    composition.validate_plan(p)
    require(p['source'] == SCIENCE and p['tests'] == TESTS, 'historical source')
    evidence = {key:authenticate(spec) for key,spec in PINS.items()}
    for key,files in evidence.items():
        if 'admission.json' in files:
            m = composition.verify_signed(json.loads(files['admission.json']), p)
            require(m['run_id'] == PINS[key]['run_id'] and m['sha'] == PINS[key]['head']
                    and m['run_attempt'] == 1, 'historical admission')
    named = set()
    named_origins = {}
    for key in ('52053940645-named','52049955662-fix','52050688092-navier'):
        files = evidence[key]
        m = composition.verify_signed(json.loads(files['admission.json']), p)
        for k, selection in m['selection'].items():
            if k == 'software' or k.startswith('mesh') or (key == '52049955662-fix' and k in ('navier',)) or (key == '52053940645-named' and k.startswith('mesh')):
                continue
            nodes = selection if isinstance(selection,list) else [selection]
            group(files,k+'/',nodes, m['caps'][k])
            require(not named.intersection(nodes), 'duplicate named result')
            named.update(nodes)
            named_origins.update({node: dict(event=key, source=m['science'], tests=m['tests']) for node in nodes})
    files = evidence['52048707377-mesh']
    m = composition.verify_signed(json.loads(files['admission.json']),p)
    require(m['science'] == SCIENCE and m['tests'] == TESTS, 'historical mesh source')
    mesh = []
    for k,node in m['selection'].items():
        if k.startswith('mesh') and k not in ('mesh02','mesh12'):
            group(files,k+'/',[node],m['caps'][k])
            mesh.append(node)
    current = evidence['52055520113-commands']
    m = composition.verify_signed(json.loads(current['admission.json']),p)
    require(m['science'] == PARENT and m['governance_delta']['source_tree'] == TREE, 'corrective source')
    for key in ('mesh02','mesh12'):
        nodes = m['selection'][key]
        group(current,key+'/',nodes,m['caps'][key])
        obs = json.loads(current[key+'/audit.json'])['observations']
        require(obs['code'] == 0 and all(c['status']=='PASS' for c in obs['summary']['checks']), 'command result')
        mesh.extend(nodes)
    require(len(mesh)==12 and set(mesh)==set(p['select']['benchmark']), 'mesh catalogue')
    initial = evidence['52053940645-named']
    initial_admission = composition.verify_signed(json.loads(initial['admission.json']), p)
    software = initial_admission['selection']['software']
    group(initial, 'software/', software, initial_admission['caps']['software'])
    revised = m['selection']['software']
    group(current, 'software/', revised, m['caps']['software'])
    require(len(software) == 25 and len(revised) == 5 and set(revised) <= set(software),
            'software impact selection')
    require(named == set(p['select']['engineering']) and len(named)==60, 'engineering selection')
    group(evidence['52002665546-wp14'],'wp14-',p['select']['wp14'])
    docs = evidence['52004938752-docs']
    docs_admission = composition.verify_signed(json.loads(docs['proof/admission.json']), p)
    require(docs_admission['run_id'] == PINS['52004938752-docs']['run_id'], 'documentation admission')
    group(docs,'proof/documentation-',p['select']['documentation'])
    mitc = evidence['52002665546-mitc4']
    require(json.loads(mitc['mitc4/supervisor.json'])['exit_code']==0, 'MITC4 supervision')
    validate_mitc_log(mitc['mitc4/pytest.log'], p['mitc4'])
    cli = evidence['52003979789-cli']
    cli_supervisor = json.loads(cli['proof/cli-supervisor.json'])
    require(cli_supervisor['exit_code'] == 0 and not cli_supervisor['timed_out']
            and not cli_supervisor['scratch_exhausted'] and not cli_supervisor['violation']
            and not cli_supervisor['artifact_budget_exceeded'] and cli['proof/cli-pytest.log'],
            'CLI evidence')
    cli_admission = composition.verify_signed(json.loads(cli['proof/admission.json']), p)
    require(cli_admission['run_id'] == PINS['52003979789-cli']['run_id'], 'CLI admission')
    wp14_admission = composition.verify_signed(json.loads(evidence['52002665546-wp14']['admission.json']), p)
    require(wp14_admission['run_id'] == PINS['52002665546-mitc4']['run_id']
            and wp14_admission['sha'] == PINS['52002665546-mitc4']['head'], 'MITC4 event binding')
    historical_groups = {
        'wp14': dict(event='52002665546-wp14', source=wp14_admission['science'], tests=wp14_admission['tests']),
        'mitc4': dict(event='52002665546-mitc4', source=wp14_admission['science'], tests=wp14_admission['tests']),
        'cli': dict(event='52003979789-cli', source=cli_admission['science'], tests=cli_admission['tests']),
        'documentation': dict(event='52004938752-docs', source=docs_admission['science'], tests=docs_admission['tests']),
    }
    transfer = transfer_scope(named, mesh, p, named_origins, historical_groups)
    fast_digest = composition.verify_fast(FAST, FAST['head'], p)
    require(len(p['fast']) == 36 and len(p['extra']) == 616, 'catalogue')
    return dict(profile='QF031_AUTHENTICATED_COMPLEMENT_V1', source=PARENT, source_tree=TREE,
                historical_source=SCIENCE, historical_tests=TESTS,
                events={k:{n:v[n] for n in ('run_id','artifact_id','head','sha256','conclusion')}
                        for k,v in PINS.items()},
                fast=FAST, fast_digest=fast_digest, named=sorted(named), mesh=sorted(mesh),
                wp14=p['select']['wp14'], mitc4=p['mitc4'], documentation=p['select']['documentation'],
                extra=p['extra'], software=sorted(software), software_rechecked=sorted(revised),
                cli_count=4, transfer=transfer, qualification=False)


# Transfer checks use the frozen source and actual Git objects on the runner.
# Static import reachability is conservative. Unresolved dynamic imports do not
# establish a transfer and are reported for explicit review.

PRODUCT_DELTA = {'src/solveur/benchmarks/dynamic.py',
                 'src/solveur/verification/tet10_mass_modal_loads.py'}
FAILED_SOURCE = '6e516a366e7115923f9f9acd1616b6df0d6f432d'

def changed(before, after, scope):
    from ci_031_contract import git
    return set(git(ROOT, 'diff', '--no-renames', '--name-only', before, after, '--', scope)
               .decode().splitlines())

def transfer_guard():
    from ci_031_contract import git, rev
    from ci_031_convergence import REVISED
    require(rev(ROOT, PARENT+'^{tree}') == TREE, 'candidate tree')
    require(changed(SCIENCE, PARENT, 'src') == PRODUCT_DELTA
            and changed(FAILED_SOURCE, PARENT, 'src') == PRODUCT_DELTA, 'source delta')
    require(not git(ROOT, 'diff', '--name-only', 'HEAD', '--', 'src', 'tests').strip()
            and not git(ROOT, 'ls-files', '--others', '--exclude-standard', '--', 'src', 'tests').strip(),
            'dirty candidate source or tests')
    require(not changed(PARENT, 'HEAD', 'src') and not changed(PARENT, 'HEAD', 'tests'),
            'candidate source or tests changed')
    require(changed(TESTS, PARENT, 'tests') == set(REVISED), 'test delta')
    require(not changed(TESTS, PARENT, 'tests/conftest.py'), 'fixture delta')
    for path, sha in REVISED.items():
        require(digest(git(ROOT, 'show', PARENT+':'+path)) == sha, 'revised test bytes')
    for path in PRODUCT_DELTA:
        validate_import_surface((ROOT/path).read_bytes())
    return REVISED

def functions(raw):
    tree = ast.parse(raw)
    return {n.name:ast.dump(n, include_attributes=False) for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}

def test_delta(path, revisions):
    from ci_031_contract import git
    if path not in revisions:
        require(not changed(TESTS, PARENT, path), 'unexpected test module change')
        return set()
    a = functions(git(ROOT, 'show', TESTS+':'+path))
    b = functions(git(ROOT, 'show', PARENT+':'+path))
    delta = {n for n in set(a)|set(b) if a.get(n) != b.get(n)}
    require(len(delta) == 1, 'unexpected revised test functions')
    def remainder(raw):
        tree = ast.parse(raw)
        tree.body = [n for n in tree.body if not (
            isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name in delta)]
        return ast.dump(tree, include_attributes=False)
    require(remainder(git(ROOT, 'show', TESTS+':'+path))
            == remainder(git(ROOT, 'show', PARENT+':'+path)), 'changed test module context')
    return delta

@lru_cache(maxsize=1)
def module_graph():
    # Read the checked-out frozen source. The caller verifies the Git delta.
    base = ROOT/'src'
    paths = {}
    for f in (base/'solveur').rglob('*.py'):
        parts = list(f.relative_to(base).with_suffix('').parts)
        if parts[-1] == '__init__':
            parts.pop()
        paths['.'.join(parts)] = f
    graph = {}
    dynamic = set()
    for mod, path in paths.items():
        package = mod if path.name == '__init__.py' else mod.rpartition('.')[0]
        deps = set()
        tree = ast.parse(path.read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                deps.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    import importlib.util
                    target = importlib.util.resolve_name('.'*node.level+(node.module or ''), package)
                else:
                    target = node.module or ''
                deps.add(target)
                deps.update(target+'.'+a.name for a in node.names)
            elif isinstance(node, ast.Call) and (
                isinstance(node.func, ast.Name) and node.func.id in ('__import__','import_module')
                or isinstance(node.func, ast.Attribute) and node.func.attr == 'import_module'):
                dynamic.add(mod)
        # Package initializers and the dispatcher import definitions only.
        # Route evidence binds the selected callable separately below.
        graph[mod] = deps & paths.keys()
    return graph, dynamic

def reachable(roots):
    graph, dynamic = module_graph()
    seen = set()
    pending = list(roots)
    while pending:
        mod = pending.pop()
        if mod in seen:
            continue
        seen.add(mod)
        pending.extend(graph.get(mod, ()))
    changed_modules = {p.removeprefix('src/').removesuffix('.py').replace('/','.') for p in PRODUCT_DELTA}
    return sorted(seen & changed_modules), sorted(seen & dynamic)

def transfer_scope(named, mesh, p, named_origins, historical_groups):
    revisions = transfer_guard()
    # Only the dispatcher-selected entrypoint is invoked for each mesh.
    from ci_031_contract import git
    runner = ast.parse(git(ROOT, 'show', PARENT+':src/solveur/benchmarks/runner.py'))
    imports = {a.asname or a.name: node.module for node in runner.body
               if isinstance(node,ast.ImportFrom) for a in node.names}
    mapping, = [node.value for node in runner.body if isinstance(node,ast.AnnAssign)
                and isinstance(node.target,ast.Name) and node.target.id == 'RUNNERS']
    routes = {k.value:imports[v.id] for k,v in zip(mapping.keys,mapping.values)}
    require(not changed(TESTS, PARENT, 'tests/verification/test_meshed_benchmarks.py'),
            'changed mesh test')
    mesh_transfer = {}
    for node in mesh:
        if 'BM-DYN-CANTILEVER-001' in node or 'tet10_mass_modal_loads' in node:
            continue
        ident = node.split('[')[-1].rstrip(']')
        module = routes[ident]
        changed_deps, dynamic = reachable([module])
        require(not changed_deps and not dynamic, 'unproven mesh route '+ident)
        mesh_transfer[node] = dict(entry_module=module, source=SCIENCE, disposition='TRANSFERRED',
                                   changed_dependencies=changed_deps)
    require(len(mesh_transfer) == 10, 'historical mesh scope')
    test_functions = {}
    groups = {}
    for category, nodes in (('engineering', named), ('wp14', p['select']['wp14']),
                            ('documentation', p['select']['documentation'])):
        records = {}
        for node in sorted(nodes):
            path, name = node.split('::', 1)
            if path not in test_functions:
                test_functions[path] = test_delta(path, revisions)
            changed_fn = test_functions[path]
            origin = named_origins.get(node) or historical_groups.get(category)
            if origin:
                require(origin['source'] in (SCIENCE, FAILED_SOURCE)
                        and origin['tests'] in (SCIENCE, FAILED_SOURCE, TESTS), 'unknown result source')
            roots, opaque = test_roots(ROOT/path)
            changed_deps, dynamic = reachable(roots)
            reasons = []
            if '::' in name:
                reasons.append('unresolved_test_class')
            if name.split('[')[0] in changed_fn:
                reasons.append('changed_test')
            if changed_deps:
                reasons.append('changed_product_dependency')
            if dynamic or opaque:
                reasons.append('unresolved_execution')
            # Only signed named results establish individual PASS. The other
            # groups retain their authenticated historical scope until their
            # event identities are bound to an exact source here.
            if node in named_origins:
                from ci_031_contract import git
                if git(ROOT, 'show', origin['tests']+':'+path) != git(ROOT, 'show', TESTS+':'+path):
                    reasons.append('different_historical_test_module')
            else:
                reasons.append('historical_event_scope')
            records[node] = dict(origin=origin or dict(event=category),
                                 disposition='HISTORICAL_ONLY' if reasons else 'TRANSFERRED',
                                 reasons=reasons, changed_dependencies=changed_deps)
        groups[category] = records
    require(len(groups['engineering']) == 60 and len(groups['wp14']) == 9
            and len(groups['documentation']) == 24, 'transfer selections')
    return dict(mesh=mesh_transfer, groups=groups,
                test_function_deltas={k:sorted(v) for k,v in test_functions.items() if v},
                source_delta=sorted(PRODUCT_DELTA), historical_source=SCIENCE,
                candidate_source=PARENT, historical_tests=TESTS,
                mitc4=dict(origin=historical_groups['mitc4'], disposition='HISTORICAL_ONLY'),
                cli=dict(origin=historical_groups['cli'], disposition='HISTORICAL_ONLY'),
                additional_disposition=additional_dispositions(p, groups['engineering']))

def test_roots(path):
    tree = ast.parse(path.read_bytes())
    roots = set()
    opaque = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(a.name for a in node.names if a.name.startswith('solveur'))
        elif isinstance(node, ast.ImportFrom) and (node.module or '').startswith('solveur'):
            roots.add(node.module)
            roots.update(node.module+'.'+a.name for a in node.names)
        elif isinstance(node, ast.Call):
            fn = node.func
            if (isinstance(fn, ast.Name) and fn.id in ('__import__','import_module')
                or isinstance(fn, ast.Attribute) and fn.attr in ('import_module','run','Popen','system','run_path')):
                opaque = True
    return roots, opaque

def validate_mitc_log(raw, labels):
    from ci_031_producer import mitc4
    rows = mitc4(raw)
    require(len(labels) == len(set(labels)) == 13 and set(rows) == set(labels),
            'MITC4 check catalogue')


def additional_dispositions(p, engineering):
    """Preserve each catalogue disposition without treating excluded work as PASS."""
    result = {}
    for node, category in sorted(p['extra'].items()):
        if category.startswith('B_'):
            require(node in engineering, 'missing engineering result')
            result[node] = dict(category=category, disposition=engineering[node]['disposition'])
        elif category == 'E_FAST':
            require(node in p['fast'], 'missing fast result')
            result[node] = dict(category=category, disposition='HISTORICAL_FAST_PASS')
        elif category.startswith(('C_', 'D_')):
            result[node] = dict(category=category, disposition='EXCLUDED_FROM_COMPLEMENT')
        else:
            raise ValueError('unknown disposition category')
    require(len(result) == 616, 'additional catalogue')
    return result

def validate_import_surface(raw):
    """Changed modules must remain definition-only at import time."""
    tree = ast.parse(raw)
    require(any(isinstance(n, ast.ImportFrom) and n.module == '__future__'
                and any(a.name == 'annotations' for a in n.names) for n in tree.body),
            'evaluated annotations')
    def literal(node):
        try:
            ast.literal_eval(node)
            return True
        except (ValueError, TypeError, SyntaxError):
            return False
    def function(node):
        require(all(isinstance(d, ast.Name) and d.id in ('staticmethod','classmethod')
                    for d in node.decorator_list)
                and all(literal(d) for d in node.args.defaults)
                and all(d is None or literal(d) for d in node.args.kw_defaults),
                'import-time function evaluation')
    def body(nodes, in_class=False):
        for node in nodes:
            if isinstance(node, (ast.Import, ast.ImportFrom)) and not in_class:
                continue
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                continue
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                function(node)
            elif isinstance(node, ast.ClassDef) and not in_class:
                require(not node.bases and not node.keywords and not node.decorator_list,
                        'import-time class evaluation')
                body(node.body, True)
            elif in_class and isinstance(node, ast.Assign) and literal(node.value) and all(
                    isinstance(t, ast.Name) for t in node.targets):
                continue
            else:
                raise ValueError('unexpected import-time statement')
    body(tree.body)
