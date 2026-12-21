let data = fetch("https://api.yapper.website/rest/v1/rpc/who_online", {
  "headers": {
    "accept": "*/*",
    "accept-language": "en-US,en;q=0.9",
    "authorization": "Bearer ",
    "content-profile": "public",
    "content-type": "application/json",
    "priority": "u=1, i",
    "x-client-info": "supabase-js/2.117.3; runtime=web"
  },
  "referrer": "https://api.yapper.website/",
  "body": "{\"sid\":\"17c3e451-26ad-4443-9842-85b804e9519f\",\"extra\":[\"da60dd51-40d0-48a3-8ae0-b3cbcaf15e24\",\"939905be-8d99-4f89-bd0b-7d486787e3ce\",\"bf309937-4dfd-4ecc-a519-288631e379c8\",\"f7012b7d-c313-4ef2-8774-45aacf3cb3d1\",\"2c016f72-a7d9-4530-8cad-6f9d08a6964c\",\"727ea368-d527-4436-9885-d2bccd4d323d\",\"01f8673e-371e-4592-bc7f-16ed5a19b3be\",\"4834f764-9486-418c-a069-d377b1fe0bda\",\"7978fcfd-6034-4fba-b762-f2bc2a9246b8\",\"ec0f9f01-37f8-4293-8287-03a3129a3967\",\"58d58680-2851-44b4-b7b2-6c72f75ebb65\",\"6ac7afd9-6782-46c4-8a92-816117950408\",\"221f0245-c767-412b-a2be-67f5b531b310\",\"6d6d3554-f789-4f81-8aea-baed4af5dc89\",\"2bb8258d-e7f2-4b0b-a4fb-d711b494573d\",\"4ffa0de2-b28c-4ecc-a8e7-73fd30e67716\",\"1e8a35c3-5c1a-47ee-b4d0-321ae1f6f42d\",\"f94a2edd-244d-4d57-9357-a8cbea647ab0\",\"6d7d00f0-7a45-4eed-aa00-a5f77c4b2f67\",\"9b7109d4-a370-4d31-970b-7501228bf83f\",\"7278d2e4-dfd2-4a9c-aa62-bb24c5fdf607\",\"b5d8d135-3100-49cd-9c24-ff296f65d1de\",\"0c7c89a6-6428-4074-b5c4-594073a2b751\",\"0807b50e-2336-420f-abc5-4ab1479dc818\",\"9f62fbb2-7041-41d8-a8c3-bc5ab0c55b20\",\"f9234ba3-e5ff-4b8e-8f48-1b2621d58411\",\"80206621-91ee-4ea2-b48d-1dc13df30250\",\"587804fa-7821-4200-bfd3-ece0d9a27493\",\"2407898b-ccf9-4e59-a0dc-f4e0fa845dc5\",\"1cff8ba4-eb80-4f8d-9a6e-bfbefc1e88d0\",\"92e5a714-36a1-4458-bd16-23801882e645\",\"ec3a377f-bf07-41b6-b087-06f0df98d636\",\"35a36824-af91-43ab-b396-c3a261946fcc\",\"f00d2a23-63e1-4b10-be21-2ece38e57362\",\"256f8b40-cf25-48f0-81b3-52a338aa9515\",\"b65d303f-f264-4c29-b20b-35c127b404f0\",\"46ce494a-1a10-4c40-a403-967a109621a4\",\"448b2ed4-d03e-4dee-857c-14e03d3f688c\",\"576c7c5e-3a12-4440-915a-cc0b9f3848c8\",\"5997b16e-1867-4b5b-9860-2032d474f20e\",\"1b98c311-6050-470c-84e1-d794ab69f269\",\"819443f0-0857-49b0-82a3-eb7f9cf263c7\",\"da302abc-7fa0-4f7a-9f3f-536d6eadfc71\",\"2f7012f2-20c7-413d-b6bb-61daf96d1142\",\"af152305-c51e-4653-9e44-70a8498c2fde\",\"5e872d4a-1892-43ce-aaae-40ecd7acd768\",\"7cf21cee-1557-4f28-9244-d5aa3a99783d\",\"78e1b7f6-7e15-42fb-9537-d9cf5dc48933\",\"2b9d1e4f-46fc-4c0b-b36c-56987726c732\",\"9a182a1b-716d-4ccc-80ab-0b94f371bfd0\",\"5b4a4d38-55f3-4939-894e-dc2cba051379\",\"ea4bd992-3f65-4388-b091-0248206d590e\",\"e9d1c3bf-289c-43f7-b662-1e8d5401c002\",\"9bf22cf2-03bc-4634-98a5-d46ad33694a9\",\"a8052eae-df21-4854-a6f6-ce5b469915f3\",\"9c94f6e7-3181-4c3d-9322-3105cbe5c741\",\"947a07ed-d009-4030-a6f0-e11e30d11ce8\",\"f1e42d68-12a0-43b0-956d-ed5b9f8fb9f2\",\"d9d7fdb7-f716-4daf-8af1-74869e82f08d\",\"bcc78f25-30d0-4f37-83d4-74162e38ab29\",\"03af87a5-20e7-4902-944d-87e0952458b6\",\"fa0ef33f-9cfe-4186-b4fc-0dc3ef7e06b9\",\"58e43b99-186c-454a-ae19-a2980f8aa17a\",\"6830b891-94ad-4882-9525-86aff76ec8e9\",\"dcca8c03-e42c-4cdf-b125-68333f877f47\",\"bc1c971a-db4f-4bfe-a0ab-570619f51e04\",\"efbaceb8-3b35-45e3-9808-cccec473b0c1\",\"1aaf7949-b49b-46dd-8b2f-31ec41906b44\",\"3b4b2f0f-6d3e-494d-a392-4251392dcb98\",\"1e15f614-cb69-44a8-8684-b4cd0c0f5834\",\"54db1cf3-d37b-4f5a-8e0b-c23d08a6923b\"],\"since\":null}",
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});

const response = await data;
console.log(await response.json());