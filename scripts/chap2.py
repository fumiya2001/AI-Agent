import asyncio

from dotenv import find_dotenv, load_dotenv
from litellm import acompletion, completion
from pydantic import BaseModel

load_dotenv(find_dotenv())

response = completion(
   model="gpt-6-luna",  #change model name if you want to such as claude-opus-5.5
   messages=[
       {"role": "system", "content": "You are a helpful assistant."},
       {"role": "user", "content": "What is the capital of France?"}
   ]
)

# check API call don't have memory of previous calls

response1 = completion(
    model="gpt-6-luna",
    messages=[{"role": "user", "content": "My name is John."}]
)

print(response1.choices[0].message.content)
# ## result: Nice to meet you, John!

response2 = completion(
    model="gpt-6-luna",
    messages=[{"role": "user", "content": "What is my name?"}]
)

print(response2.choices[0].message.content)
## result: I don't know you haven't told me your name in this conversation.

## solution to maintain memory of previous calls
messages = []

messages.append({"role": "user", "content": "My name is John."})
response1 = completion(model="gpt-6-luna", messages=messages)
assistant_message1 = response1.choices[0].message.content
messages.append({"role": "assistant", "content": assistant_message1})
print(assistant_message1)

messages.append({"role": "user", "content": "What is my name?"})
response2 = completion(model="gpt-6-luna", messages=messages)
assistant_message2 = response2.choices[0].message.content
messages.append({"role": "assistant", "content": assistant_message2})
print(assistant_message2)

print(messages)

## how to get structured output from the model using pydantic
class ExtractedInfo(BaseModel):
    name: str
    email: str
    phone: str | None=None

response = completion(
    model="gpt-6-luna",
    messages=[{
        "role": "user",
        "content": "My name is John Smith, my email is john@example.com and my phone is 123-456-7890."
    }],
    response_format=ExtractedInfo
)

result = response.choices[0].message.content
print(result)

## asynchronous call to the model
async def get_response(prompt: str) -> str:
    response = await acompletion(
        model="gpt-6-luna",
        messages=[{"role": "user", "content": prompt}]
    )

    return response.choices[0].message.content

async def main():
    prompts = [
        "What is 2 + 2?",
        "What is the capital of Japan?",
        "Who wrote Romeo and Juliet?"
    ]

    tasks = [get_response(prompt) for prompt in prompts]
    results = await asyncio.gather(*tasks)

    for prompt, result in zip(prompts, results):
        print(f"QL {prompt}")
        print(f"A: {result}\n")

if __name__ == "__main__":
    asyncio.run(main())